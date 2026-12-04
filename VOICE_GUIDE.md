# Voice prototype 0.5

Voice is optional and starts off. Text chat still works independently. No transcription model, server, system voice or microphone is downloaded or installed by Seneca.

## Use it

1. Right-click Seneca → Settings → Open Study → **Voice…**.
2. Choose **Connection** and configure an OpenAI-compatible transcription service. This is separate from the chat provider.
3. Enable push-to-talk, then choose your microphone input. Use Refresh inputs after connecting a device.
4. Hold **Hold to talk** while speaking, then release. A red RECORDING indicator and elapsed time are visible only while capture is active. Recording stops at 20 seconds. If the OS asks for permission, allow it only if you want voice, then hold the button again.
5. Review the recording's destination, model, duration and size. Listen to it if desired. **Cancel** discards it without sending; **Send recording** sends that audio for transcription.
6. The transcript is appended to your Study draft. Correct it, then press **Send** to ask the tutor. Cloud tutoring retains its separate exact-text request preview. Transcription never submits a tutor question automatically.
7. Optionally enable **Read new tutor replies aloud** and select an installed system voice. Read last reply replays the last received answer. Playback uses the system default output.

**Stop voice / discard recording** stops speech, discards active unsent recording and cancels transcription. Starting a new recording interrupts speech. Closing Voice switches both voice options off; closing Study or quitting also stops voice. Switching focus away during capture discards it. Pressing Send/New chat also cancels in-progress voice work. Pause on the avatar affects animation; use Voice Stop to stop microphone/transcription/playback.

## Transcription connection

- **Local:** an independently installed server that implements POST `/audio/transcriptions`. The example base `http://127.0.0.1:8000/v1` is a placeholder for such a server, not an included service. Enter that server's actual model ID. Only literal loopback addresses are permitted; localhost becomes 127.0.0.1.
- **Cloud:** your provider's HTTPS base URL, transcription model ID and API key if required. For a compatible service, `whisper-1` is an example model ID, not a guarantee that every provider supports it. Saving makes no request. Each audio upload requires the recording review.
- **Ollama chat alone is not a transcription service.** Keep your chat provider configured separately. Do not point the Voice connection at a chat-only server and expect audio recognition.

The wire format is multipart form data with `file=question.wav`, `model` and `response_format=json`. It expects JSON `{"text":"..."}`. Only the approved recording/model are sent; no chat history accompanies transcription. Keys use a native authorization header. Redirects are refused, TLS validation stays enabled, local traffic bypasses proxies, and request/response sizes and timeouts are bounded.

## Privacy and limits

There is no wake word, ambient/background listening, streaming conversation or voice-controlled desktop tool. Audio is captured only while the opt-in push-to-talk button is held (up to 20 seconds), and is kept in process memory. Seneca writes no audio files, transcripts, settings or keys to disk. Stop cannot recall audio already transmitted to a provider. Local describes the endpoint address, not a promise about an independently installed server's downstream processing.

The app uses installed system speech voices and does not upload reply text to a Seneca TTS provider. The selected system engine and any third-party installed voice retain their own configuration/behavior. System speech can read mathematics/code awkwardly; read the written answer as well. Playback preview depends on Qt Multimedia and system output support.

Transcription/tutoring can be inaccurate. A real chat model, speech recognizer and actual Windows microphone/speaker path have not been evaluated here. The development tests use clearly labeled synthetic audio, microphone/speech adapters and a local protocol fixture; they never open a real microphone or claim recognized speech.

If no microphone is listed, check the device connection, Windows Settings → Privacy & security → Microphone, and permission for desktop apps. If no system voice works, check installed Windows speech/language voices and default audio output. Seneca shows an error and keeps text tutoring usable. It does not change system permissions automatically.

## 0.8 voice and output choices

Single-click the avatar for Hold to talk; configure the independent transcription connection in Voice & speakers. Hold/release records only with visible active controls; review before upload, then edit the transcript and press Send separately. Choose system default or a listed speaker. Missing selected devices fail visibly without silent rerouting. Native system output routing uses Windows System.Speech; some installed voices work only through the default engine.

Fish Audio is an optional separate speech provider at https://api.fish.audio/v1/tts. Save its key and optional voice/reference ID in the Fish settings; the model selector lists documented supported models. Review/edit exact speech text before every request. Saving does not send a request. Audio remains in memory, no voice cloning is included, and provider pricing/quotas may change. Speech starts off every launch. Automated tests use synthetic bytes and mocked devices, not real Fish accounts or audible playback.
