# Seneca cloud setup

## Supabase

1. Select a dedicated Supabase project and apply the SQL in `migrations/` using the linked Supabase CLI. Use a disposable project for the integration test.
2. Enable email/password with email confirmation, configure SMTP for public signups, and enable Google in Supabase Auth. Register the project's `/auth/v1/callback` endpoint with Google. Set the Auth Site URL to the deployed Seneca web origin and allowlist its exact `/auth/callback` URL.
3. Enable the Supabase OAuth 2.1 server. Set the authorization path to `/oauth/consent`. Register a public client named **Seneca Desktop** with the exact redirect URI `seneca-study://auth/callback`, grant types `authorization_code` and `refresh_token`, and token endpoint authentication method `none`. Copy the client ID to the website and desktop configuration.
4. The first release creates no application buckets and exposes no uploads. Before adding storage, assign every object its authenticated owner's UUID, add private bucket policies, and verify deletion with real objects. Confirm backup and audit retention for the production project before publishing the privacy policy.

## Vercel and desktop builds

Set the Vercel project root to `web` and framework to Next.js. Configure the environment names in [web/.env.example](../web/.env.example) using Vercel's environment settings. Set `SENECA_SITE_URL` to the canonical HTTPS origin. Keep `SUPABASE_SERVICE_ROLE_KEY` and `CRON_SECRET` in Vercel's server environment. The daily Vercel Cron job retries account deletions that were interrupted or had too many objects for an immediate response.

Desktop packages use the [public production configuration](../desktop/production-cloud.json). To target a different project, set all four variables in the [desktop example](../desktop/.env.example) before a local build, or in GitHub repository variables for CI builds. Source runs read these values from the process environment. Use an `sb_publishable_` key for all desktop builds. Windows setup and the macOS bundle register the native callback. A source run or portable Windows binary requires its own OS protocol registration for browser handoff.

## Cloud Study

The website’s **Study** page and the desktop’s **Settings → Account → Cloud Study** share account-owned notes and assignments. On desktop, enable the encrypted offline cache per device. Use **Copy from this device** to review and save individual local items to the cloud library.

Study items use a versioned write API with operation IDs and a paged change feed. When an edit arrives with an older base version, the server keeps the current record and creates a conflict copy for the incoming edit. A stale delete leaves the newer item intact. Attachments are stored with the local workbook. Cloud exports include the study library, and deleting the account cascades to study rows and operation receipts.

## Verify

Run `python supabase/tests/isolation.py` from the repository root with `SENECA_SUPABASE_URL`, `SENECA_SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SERVICE_ROLE_KEY` set for a disposable project. Set `SENECA_OAUTH_CLIENT_ID` to include the PKCE exchange, refresh and native revocation checks. The test creates two users, verifies owner isolation, and syncs a setting through two independent SQLite databases, including an offline restart and a lost HTTP response. It also tests revocation, deletion fencing and the Auth cascade. Run the packaged desktop acceptance with the OS keychain and actual browser handoff before releasing.

Run `python supabase/tests/shared_study.py` with the same disposable-project variables to check study isolation, offline edits, conflicting edits and deletion.

For local web development, supply the web environment variables through the shell and run `npm ci` and `npm run dev` in `web/`. Run `npm run build` there for a production build.


## Quiz Engine & FSRS Migration + Edge Function

1. Push database migrations (including `202612040200_quiz_engine.sql`):
   ```sh
   supabase db push
   ```
2. Set Edge Function secrets for server-only quiz generation (never call the LLM from client code):
   ```sh
   supabase secrets set GEMINI_API_KEY=<your-key>
   supabase secrets set SENECA_QUIZ_PROVIDER=gemini
   supabase secrets set SENECA_QUIZ_MODEL=gemini-4-hydrogen
   supabase secrets set SENECA_DAILY_QUIZ_CAP=15
   ```
   To swap providers to any OpenAI-compatible endpoint:
   ```sh
   supabase secrets set SENECA_QUIZ_PROVIDER=openai_compatible
   supabase secrets set OPENAI_API_KEY=<your-key>
   supabase secrets set SENECA_OPENAI_BASE_URL=https://api.openai.com/v1
   supabase secrets set SENECA_QUIZ_MODEL=<model-id>
   ```
3. Deploy the quiz generator Edge Function:
   ```sh
   supabase functions deploy generate-quiz
   ```
4. Verify `@seneca/core` tests (includes the 3-note -> offline play -> FSRS queue update E2E flow):
   ```sh
   cd packages/core && npm test
   ```
