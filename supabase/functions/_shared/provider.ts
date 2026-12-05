// Swappable LLM provider wrapper. Generation runs strictly inside Supabase Edge Functions.

export interface LLMMessage {
  role: 'system' | 'user';
  content: string;
}

export interface LLMTokenUsage {
  promptTokens: number;
  completionTokens: number;
  totalTokens: number;
}

export interface LLMResponse {
  text: string;
  usage: LLMTokenUsage;
  provider: string;
  model: string;
}

export interface LLMProvider {
  readonly name: string;
  readonly model: string;
  generateJson(messages: LLMMessage[], temperature?: number): Promise<LLMResponse>;
}

export const DEFAULT_QUIZ_MODEL = 'gemini-4-hydrogen';

export class GeminiProvider implements LLMProvider {
  readonly name = 'gemini';
  constructor(
    private readonly apiKey: string,
    readonly model: string = DEFAULT_QUIZ_MODEL,
    private readonly baseUrl: string = 'https://generativelanguage.googleapis.com/v1beta',
  ) {}

  async generateJson(messages: LLMMessage[], temperature = 0.2): Promise<LLMResponse> {
    const systemText = messages.filter(m => m.role === 'system').map(m => m.content).join('\n\n');
    const userContents = messages.filter(m => m.role !== 'system').map(m => ({
      role: 'user',
      parts: [{ text: m.content }],
    }));

    const endpoint = `${this.baseUrl.replace(/\/$/, '')}/models/${encodeURIComponent(this.model)}:generateContent?key=${encodeURIComponent(this.apiKey)}`;
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        systemInstruction: systemText ? { parts: [{ text: systemText }] } : undefined,
        contents: userContents,
        generationConfig: {
          temperature,
          responseMimeType: 'application/json',
        },
      }),
    });

    if (!res.ok) {
      const errBody = await res.text().catch(() => '');
      throw new Error(`Gemini provider failed (${res.status}): ${errBody.slice(0, 300)}`);
    }

    const json = await res.json();
    const text = json?.candidates?.[0]?.content?.parts?.map((p: { text?: string }) => p.text ?? '').join('') ?? '';
    const meta = json?.usageMetadata ?? {};
    const promptTokens = Number(meta.promptTokenCount ?? 0);
    const completionTokens = Number(meta.candidatesTokenCount ?? 0);
    const totalTokens = Number(meta.totalTokenCount ?? promptTokens + completionTokens);
    return { text, usage: { promptTokens, completionTokens, totalTokens }, provider: this.name, model: this.model };
  }
}

export class OpenAICompatibleProvider implements LLMProvider {
  readonly name: string;
  constructor(
    private readonly apiKey: string,
    readonly model: string = DEFAULT_QUIZ_MODEL,
    private readonly baseUrl: string = 'https://openrouter.ai/api/v1',
    providerName = 'openai-compatible',
  ) {
    this.name = providerName;
  }

  async generateJson(messages: LLMMessage[], temperature = 0.2): Promise<LLMResponse> {
    const endpoint = `${this.baseUrl.replace(/\/$/, '')}/chat/completions`;
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${this.apiKey}`,
      },
      body: JSON.stringify({
        model: this.model,
        temperature,
        response_format: { type: 'json_object' },
        messages,
      }),
    });

    if (!res.ok) {
      const errBody = await res.text().catch(() => '');
      throw new Error(`${this.name} provider failed (${res.status}): ${errBody.slice(0, 300)}`);
    }

    const json = await res.json();
    const text = String(json?.choices?.[0]?.message?.content ?? '');
    const u = json?.usage ?? {};
    const promptTokens = Number(u.prompt_tokens ?? 0);
    const completionTokens = Number(u.completion_tokens ?? 0);
    const totalTokens = Number(u.total_tokens ?? promptTokens + completionTokens);
    return { text, usage: { promptTokens, completionTokens, totalTokens }, provider: this.name, model: this.model };
  }
}

export function createProviderFromEnv(env: Record<string, string | undefined>): LLMProvider {
  const providerKind = (env.SENECA_QUIZ_PROVIDER ?? 'gemini').toLowerCase();
  const model = env.SENECA_QUIZ_MODEL || DEFAULT_QUIZ_MODEL;

  if (providerKind === 'openai' || providerKind === 'openrouter' || providerKind === 'openai-compatible') {
    const key = env.SENECA_LLM_API_KEY || env.OPENROUTER_API_KEY || env.OPENAI_API_KEY;
    if (!key) throw new Error('Missing server-side LLM API key for OpenAI-compatible provider.');
    const base = env.SENECA_LLM_BASE_URL || (providerKind === 'openai' ? 'https://api.openai.com/v1' : 'https://openrouter.ai/api/v1');
    return new OpenAICompatibleProvider(key, model, base, providerKind);
  }

  const geminiKey = env.GEMINI_API_KEY || env.SENECA_LLM_API_KEY;
  if (!geminiKey) throw new Error('Missing GEMINI_API_KEY in Edge Function secrets.');
  return new GeminiProvider(geminiKey, model, env.GEMINI_BASE_URL || 'https://generativelanguage.googleapis.com/v1beta');
}
