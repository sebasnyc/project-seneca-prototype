# Free AI tutoring through OpenRouter

Seneca includes a dedicated **OpenRouter · free models** preset under Mainframe / Study → AI connection. It uses the existing native HTTPS chat-completions client; no SDK or additional dependency is required.

## Setup

Create an OpenRouter account and an API key at https://openrouter.ai/settings/keys. Select the preset, leave the model at `openrouter/free`, paste the key, and Save. The base URL is fixed at `https://openrouter.ai/api/v1`. Saving neither checks the key nor sends a request.

Type a study question and press Send. The native cloud preview shows the exact destination, model, messages and zero-price policy. Only **Send to cloud** submits it. Cancel leaves the draft intact.

![OpenRouter connection preset](docs/images/openrouter.png)

## Free-model policy

The preset accepts `openrouter/free` or a listed model ID ending in `:free`. Not every model has a free variant. The router selects among available free models, so the underlying model can vary between requests. No paid model fallback array, paid plugin or auto router is added. Each request includes `provider.max_price` with prompt, completion and per-request prices set to zero. The generic Custom Cloud option is separate, does not apply this policy, and may incur charges if explicitly configured with a paid model.

OpenRouter controls model availability, account eligibility, quotas and provider policies. Free access is not unlimited. Seneca does not purchase credits, automatically upgrade, retry in a loop or switch to a paid model. There is no guarantee of tutoring quality or uptime.

## Keys and privacy

The key stays outside the request-preview body and avatar bridge. On Windows, the connection, key, chat and draft are saved in the current-user DPAPI-protected profile under LocalAppData/Seneca, outside the install folder, and restored after restarts and updates. Restoring makes no provider request. Changing connection type clears the key field so it is not carried automatically to another provider. Keys are never committed to the repository.

Cloud requests include the visible question, tutoring instructions and bounded completed chat history; imported text can be part of that draft. OpenRouter and the selected model provider process that content under their own policies. Review their settings before sharing sensitive material.

This preset is for text tutoring. Microphone capture and reviewed transcription retain their separate optional provider configuration.

## Troubleshooting

- Authentication failure: check the OpenRouter API key and model/account access.
- HTTP 402: check account balance and key/account credit limits. The free preset does not select a paid model.
- HTTP 429: wait for capacity/quota to recover or choose another listed free variant. There is no paid fallback.
- No free provider / HTTP 404, 502 or 503: try again later or use a currently available free model ID.
- Timeout: free services can be busy. Stop and retry deliberately.

## Provider references

Verified against provider documentation on 2026-11-16:

- Free router: https://openrouter.ai/docs/guides/routing/routers/free-models-router
- Free variants and fallback billing: https://openrouter.ai/docs/guides/routing/model-variants/free
- Zero-price routing limits: https://openrouter.ai/docs/guides/routing/provider-selection
- Current account and usage limits: https://openrouter.ai/docs/api/reference/limits

The public model catalog was checked and listed `openrouter/free` with zero prompt/completion prices. No real account key, remote AI conversation or tutoring-quality evaluation was used for development validation.
