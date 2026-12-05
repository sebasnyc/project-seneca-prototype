"""Offline Engineering Assistant guides, curated starter resources, and local project tracking."""
from dataclasses import dataclass
from datetime import datetime, timezone
import re
from urllib.parse import urlsplit
import uuid

from .workspace_core import key, text


CATEGORIES = (
    'All',
    'Websites',
    'Software & Desktop',
    'APIs & Backends',
    'AI & Data',
    'Hardware & Electrical',
    'Robotics & Mechanical',
    'Civil & Systems',
    'Mobile & Games',
)

AI_DISCIPLINES = (
    'Software & Web',
    'Hardware & Electrical',
    'Mechanical & Robotics',
    'Civil & Environmental',
    'AI, Data & Research',
    'Mobile & Games',
    'Other / Interdisciplinary',
)

CUSTOM_BLUEPRINT_ID = 'custom-ai'

PROMPT_FOCUSES = {
    'kickoff': 'Project kickoff & milestones',
    'architecture': 'Architecture & folder layout',
    'resources': 'Tools & learning resources',
    'debug': 'Debugging & troubleshooting plan',
    'launch': 'Testing, packaging & launch checklist',
}


@dataclass(frozen=True)
class ResourceLink:
    label: str
    url: str
    note: str


@dataclass(frozen=True)
class GuideStep:
    title: str
    detail: str
    command: str = ''


@dataclass(frozen=True)
class ProjectBlueprint:
    id: str
    title: str
    category: str
    difficulty: str
    summary: str
    when_to_choose: str
    prerequisites: tuple
    starter_stack: tuple
    structure: str
    steps: tuple
    pitfalls: tuple
    resources: tuple
    checklist: tuple


BLUEPRINTS = (
    ProjectBlueprint(
        id='static-website',
        title='Static & Portfolio Website',
        category='Websites',
        difficulty='Beginner-friendly',
        summary='Build a fast, zero-backend website using clean HTML, CSS, and lightweight JavaScript.',
        when_to_choose='Best for personal portfolios, landing pages, project showcases, club sites, and documentation pages.',
        prerequisites=(
            'Git installed and a GitHub account for version control and free static hosting',
            'A code editor such as VS Code with a Live Server preview extension',
            'Optional: Node.js LTS only if you later add a bundler or CSS pipeline',
        ),
        starter_stack=(
            ('Markup', 'Semantic HTML5', 'Accessible structure, SEO meta tags, and clean navigation'),
            ('Styling', 'Modern CSS (Flexbox & Grid)', 'Responsive layouts with CSS variables for light/dark themes'),
            ('Interactivity', 'Vanilla JavaScript (ES Modules)', 'Menus, filters, form validation, and theme toggles'),
            ('Hosting', 'GitHub Pages / Cloudflare Pages / Netlify', 'Free HTTPS static hosting straight from a Git repo'),
        ),
        structure=(
            'my-website/\n'
            '  index.html\n'
            '  styles/main.css\n'
            '  scripts/app.js\n'
            '  assets/images/\n'
            '  README.md\n'
            '  .gitignore'
        ),
        steps=(
            GuideStep('Initialize folder and Git', 'Create your project folder, initialize Git, and add a README and .gitignore before writing pages.', 'git init && git status'),
            GuideStep('Write semantic HTML skeleton', 'Start with header, nav, main, section, and footer landmarks in index.html so layout and accessibility work out of the box.'),
            GuideStep('Add responsive CSS tokens', 'Define colors, spacing, and typography variables in :root, then build mobile-first Flexbox and Grid sections.'),
            GuideStep('Add progressive JavaScript', 'Keep scripts in scripts/app.js with defer or type="module" so core content renders even before JS runs.'),
            GuideStep('Check responsiveness & accessibility', 'Test desktop and mobile widths in browser DevTools, verify keyboard Tab navigation, and check image alt text.'),
            GuideStep('Deploy to static hosting', 'Push to GitHub and enable GitHub Pages (or connect to Netlify / Cloudflare Pages) for automatic HTTPS deploys.', 'git push -u origin main'),
        ),
        pitfalls=(
            'Using absolute local file paths like C:\\Users\\... instead of relative paths (./styles/main.css).',
            'Shipping huge uncompressed PNG/JPG hero images that slow mobile loading.',
            'Skipping mobile viewport meta tag (<meta name="viewport" content="width=device-width, initial-scale=1.0">).',
        ),
        resources=(
            ResourceLink('MDN Web Docs: Getting started with the web', 'https://developer.mozilla.org/en-US/docs/Learn_web_development/Getting_started', 'Step-by-step HTML, CSS, and JS fundamentals'),
            ResourceLink('web.dev Learn HTML & CSS', 'https://web.dev/learn', 'Modern responsive layout, accessibility, and performance guides'),
            ResourceLink('GitHub Pages Documentation', 'https://docs.github.com/en/pages', 'Free HTTPS hosting directly from a GitHub repository'),
            ResourceLink('Cloudflare Pages Docs', 'https://developers.cloudflare.com/pages/', 'Fast global static site hosting with Git integration'),
        ),
        checklist=(
            'Create project folder, Git repo, and .gitignore',
            'Build index.html with semantic sections and viewport meta tag',
            'Style responsive layout and typography in styles/main.css',
            'Add interactive UI behavior in scripts/app.js',
            'Verify mobile layout, contrast, and alt text in DevTools',
            'Publish live via GitHub Pages, Netlify, or Cloudflare Pages',
        ),
    ),
    ProjectBlueprint(
        id='fullstack-web',
        title='Modern Full-Stack Web App',
        category='Websites',
        difficulty='Intermediate',
        summary='Build an interactive web application with a React/TypeScript frontend, backend routes, and persistent database.',
        when_to_choose='Best for dashboards, SaaS MVPs, collaborative student tools, booking apps, and anything needing user accounts or stored data.',
        prerequisites=(
            'Node.js LTS (20+ or 22+) and npm/pnpm installed locally',
            'Git + GitHub repository with a .gitignore that ignores node_modules and .env*',
            'Basic familiarity with HTML/CSS, JavaScript/TypeScript, and HTTP requests',
        ),
        starter_stack=(
            ('Frontend', 'React + TypeScript (Vite or Next.js)', 'Component UI, routing, and compile-time type safety'),
            ('Styling', 'Tailwind CSS or CSS Modules', 'Consistent spacing, utility classes, or scoped styles'),
            ('Database', 'PostgreSQL or SQLite (Prisma / Drizzle)', 'Structured schema, migrations, and safe parameterized queries'),
            ('Deployment', 'Vercel / Render / Fly.io', 'Managed previews, HTTPS, and environment variable secrets'),
        ),
        structure=(
            'my-web-app/\n'
            '  src/\n'
            '    components/\n'
            '    pages/ (or app/)\n'
            '    lib/api.ts\n'
            '  server/ (or api routes)\n'
            '  .env.example\n'
            '  package.json\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Scaffold app & TypeScript', 'Start with a clean Vite React-TS or Next.js template and verify the local dev server runs.', 'npm create vite@latest my-web-app -- --template react-ts'),
            GuideStep('Design data model first', 'Sketch your core entities (users, items, sessions) and write down the exact API endpoints or server actions needed.'),
            GuideStep('Set up .env.example safely', 'Put secret keys and DB URLs only in .env (gitignored) and document required variable names in .env.example.'),
            GuideStep('Connect UI state to API', 'Build loading, empty, and error states for every fetch call so the app never silently hangs.'),
            GuideStep('Add input validation & auth checks', 'Validate every request body on the server too — client-side validation alone can be bypassed.'),
            GuideStep('Test build & deploy preview', 'Run the production build locally before deploying to catch TypeScript or bundling errors early.', 'npm run build'),
        ),
        pitfalls=(
            'Committing .env files or placing private API keys in frontend VITE_/NEXT_PUBLIC_ variables.',
            'Skipping server-side authorization checks when fetching or modifying records by ID.',
            'Installing too many UI/state libraries before building the first end-to-end feature.',
        ),
        resources=(
            ResourceLink('React Official Learn Guide', 'https://react.dev/learn', 'Components, hooks, state management, and effects'),
            ResourceLink('Vite Getting Started', 'https://vite.dev/guide/', 'Fast modern frontend tooling and production bundling'),
            ResourceLink('Next.js Documentation', 'https://nextjs.org/docs', 'Full-stack React framework with routing and server endpoints'),
            ResourceLink('TypeScript Handbook', 'https://www.typescriptlang.org/docs/handbook/intro.html', 'Practical static typing for safer JavaScript projects'),
        ),
        checklist=(
            'Scaffold frontend project and verify local dev server',
            'Add .gitignore excluding .env, dist, and node_modules',
            'Define core data schema and .env.example template',
            'Implement core CRUD/API route with server-side validation',
            'Build UI views with loading, empty, and error states',
            'Run production build and deploy staging preview',
        ),
    ),
    ProjectBlueprint(
        id='backend-api',
        title='Backend REST API Service',
        category='APIs & Backends',
        difficulty='Intermediate',
        summary='Create a clean, documented, testable HTTP API service using Python FastAPI.',
        when_to_choose='Best when powering a web frontend, mobile app, webhook service, or microservice that needs structured JSON endpoints.',
        prerequisites=(
            'Python 3.11+ with virtual environment support (venv)',
            'Git and an API tester (browser Swagger UI, curl, or Postman/Insomnia)',
            'Optional: Docker Desktop for consistent database/container testing',
        ),
        starter_stack=(
            ('Framework', 'FastAPI + Uvicorn', 'Fast async Python API with automatic interactive OpenAPI docs'),
            ('Validation', 'Pydantic v2', 'Strict request/response schemas and clear 422 validation errors'),
            ('Storage', 'SQLite (start) -> PostgreSQL (scale)', 'Simple local file DB to start, clean upgrade path for production'),
            ('Testing', 'pytest + httpx TestClient', 'Fast endpoint tests without needing a separate server process'),
        ),
        structure=(
            'my-api/\n'
            '  app/\n'
            '    main.py\n'
            '    models.py\n'
            '    routes/\n'
            '    config.py\n'
            '  tests/test_api.py\n'
            '  .env.example\n'
            '  requirements.txt'
        ),
        steps=(
            GuideStep('Create isolated virtual env', 'Always isolate project packages inside .venv before installing FastAPI or database drivers.', 'python -m venv .venv'),
            GuideStep('Create health & version endpoint', 'Boot FastAPI with GET /health returning {"status": "ok"} and verify auto-generated docs at /docs.', 'uvicorn app.main:app --reload'),
            GuideStep('Define Pydantic request/response models', 'Separate input schemas from database models so internal fields never leak in JSON replies.'),
            GuideStep('Add persistence & error handling', 'Return clear 400/404/409 responses with consistent error payloads instead of raw tracebacks.'),
            GuideStep('Configure CORS & rate/size bounds', 'Allow only explicit frontend origins in CORS and bound request payload sizes.'),
            GuideStep('Write automated endpoint tests', 'Cover happy paths, invalid payloads, and auth failures with pytest before deploying.', 'pytest'),
        ),
        pitfalls=(
            'Leaving CORS allow_origins=["*"] enabled alongside credentials in production.',
            'Storing secrets or database passwords directly in config.py instead of environment variables.',
            'Writing business logic directly inside route handlers instead of testable service functions.',
        ),
        resources=(
            ResourceLink('FastAPI Official Tutorial', 'https://fastapi.tiangolo.com/tutorial/', 'Complete walkthrough of routes, Pydantic models, and dependencies'),
            ResourceLink('Pydantic Documentation', 'https://docs.pydantic.dev/latest/', 'Data validation and settings management in Python'),
            ResourceLink('pytest Documentation', 'https://docs.pytest.org/en/stable/', 'Writing and running reliable Python unit and API tests'),
            ResourceLink('OWASP API Security Top 10', 'https://owasp.org/API-Security/', 'Essential checklist for auth, object-level access, and rate limits'),
        ),
        checklist=(
            'Create .venv and pin dependencies in requirements.txt',
            'Implement /health endpoint and verify Swagger /docs',
            'Define Pydantic schemas for requests and responses',
            'Wire database layer and explicit error status codes',
            'Restrict CORS origins and load config from environment',
            'Add pytest coverage for core endpoints and edge cases',
        ),
    ),
    ProjectBlueprint(
        id='python-desktop',
        title='Python Desktop App (Qt / PySide6)',
        category='Software & Desktop',
        difficulty='Intermediate',
        summary='Build a native Windows/macOS desktop application with PySide6, clean domain separation, and standalone installer packaging.',
        when_to_choose='Best for desktop utilities, productivity tools, local-first apps, and companion interfaces like Seneca.',
        prerequisites=(
            'Python 3.11+ with venv',
            'PySide6 (Qt for Python) for native widgets, dialogs, and system tray/shortcuts',
            'PyInstaller (plus Inno Setup 6 on Windows) when ready to ship standalone builds',
        ),
        starter_stack=(
            ('UI Toolkit', 'PySide6 (Qt 6)', 'Native cross-platform windows, layouts, accessibility, and QNetworkAccessManager'),
            ('Architecture', 'Pure core modules + thin Qt UI', 'Test domain logic without booting GUI windows'),
            ('Testing', 'unittest / pytest + offscreen Qt tests', 'Verify core state and widget behavior in CI'),
            ('Packaging', 'PyInstaller + Inno Setup / macOS BUNDLE', 'Ship standalone executables with no Python install required'),
        ),
        structure=(
            'my-desktop-app/\n'
            '  app_pkg/\n'
            '    __init__.py\n'
            '    __main__.py\n'
            '    core.py\n'
            '    window.py\n'
            '    assets/\n'
            '  tests/test_core.py\n'
            '  App.spec\n'
            '  requirements.txt'
        ),
        steps=(
            GuideStep('Separate domain logic from Qt widgets', 'Keep validation, file parsing, and state transitions in pure Python modules with zero Qt imports.'),
            GuideStep('Build the main window & layouts', 'Use QVBoxLayout/QHBoxLayout/QScrollArea instead of fixed pixel coordinates so DPI scaling works cleanly.'),
            GuideStep('Keep network & file work off the UI thread', 'Use Qt Network signals or bounded workers so slow operations never freeze the window.'),
            GuideStep('Store user data outside the install dir', 'Save user settings/profiles in LocalAppData (Windows) or Application Support (macOS) so updates preserve data.'),
            GuideStep('Bundle third-party licenses & icons', 'Include app icon, LICENSE, and dependency notices in your PyInstaller spec early.'),
            GuideStep('Run smoke & frozen EXE checks', 'Test the frozen binary in a clean temp directory before distributing an installer.', 'python -m PyInstaller --noconfirm App.spec'),
        ),
        pitfalls=(
            'Writing user config inside the Program Files / app installation folder where updates overwrite or fail permissions.',
            'Running blocking requests.get() or heavy loops directly on the Qt main thread.',
            'Forgetting to pass QT_QPA_PLATFORM=offscreen in headless CI UI tests.',
        ),
        resources=(
            ResourceLink('Qt for Python (PySide6) Docs', 'https://doc.qt.io/qtforpython-6/', 'Official widgets, layouts, signals/slots, and packaging docs'),
            ResourceLink('PyInstaller Manual', 'https://pyinstaller.org/en/stable/', 'Bundling Python desktop apps into standalone executables'),
            ResourceLink('Inno Setup Documentation', 'https://jrsoftware.org/ishelp/', 'Creating clean Windows installers from a PyInstaller folder'),
            ResourceLink('Python Packaging User Guide', 'https://packaging.python.org/en/latest/', 'Project layout, dependencies, and virtual environment standards'),
        ),
        checklist=(
            'Set up .venv and install PySide6',
            'Implement pure-Python core module with unit tests',
            'Build responsive Qt main window with accessible names',
            'Configure local user-data directory outside install path',
            'Add PyInstaller spec with icons and license notices',
            'Build standalone EXE and verify startup/smoke checks',
        ),
    ),
    ProjectBlueprint(
        id='cli-tool',
        title='CLI Developer Tool',
        category='Software & Desktop',
        difficulty='Beginner-friendly',
        summary='Build a reliable command-line tool with clean subcommands, helpful errors, and installable packaging.',
        when_to_choose='Best for developer automation, file converters, project scaffolds, build scripts, and terminal utilities.',
        prerequisites=(
            'Python 3.11+ (with argparse or Typer) or Node.js LTS',
            'Git repository with a pyproject.toml or package.json entrypoint',
        ),
        starter_stack=(
            ('CLI Parser', 'Python argparse (stdlib) or Typer', 'Clean --help output, subcommands, flags, and exit codes'),
            ('Packaging', 'pyproject.toml [project.scripts]', 'Install globally with pipx or pip install -e .'),
            ('Output', 'Rich or clean plain-text + --json flag', 'Human-friendly terminal formatting plus scriptable JSON'),
            ('Tests', 'pytest / unittest subprocess + unit tests', 'Verify exit codes, stdout/stderr, and edge cases'),
        ),
        structure=(
            'my-cli/\n'
            '  src/my_cli/\n'
            '    __init__.py\n'
            '    cli.py\n'
            '    core.py\n'
            '  tests/test_cli.py\n'
            '  pyproject.toml\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Define CLI contract first', 'Write down your subcommands, flags, default behaviors, and non-zero exit codes before coding.'),
            GuideStep('Keep logic out of argument parsing', 'Have cli.py parse args and call pure functions in core.py so everything is easy to test.'),
            GuideStep('Support --dry-run and safe defaults', 'Never overwrite or delete user files without an explicit flag or confirmation.'),
            GuideStep('Add pyproject.toml entrypoint', 'Register console_scripts so users can invoke your tool directly by name.', 'pip install -e .'),
            GuideStep('Test flags and error paths', 'Test invalid paths, missing arguments, and --help output automatically.'),
        ),
        pitfalls=(
            'Printing errors to stdout instead of stderr or returning exit code 0 when a command fails.',
            'Hardcoding OS-specific path separators instead of using pathlib.Path.',
            'Destructive defaults that overwrite existing files without warning.',
        ),
        resources=(
            ResourceLink('Python argparse Tutorial', 'https://docs.python.org/3/howto/argparse.html', 'Standard-library CLI parsing without external dependencies'),
            ResourceLink('Command Line Interface Guidelines', 'https://clig.dev/', 'Best practices for flags, help text, signals, and errors'),
            ResourceLink('Python pyproject.toml Guide', 'https://packaging.python.org/en/latest/guides/writing-pyproject-toml/', 'Configuring entrypoints and package metadata'),
        ),
        checklist=(
            'Document commands, flags, and exit codes in README',
            'Implement core logic separated from CLI entrypoint',
            'Configure pyproject.toml script entrypoint',
            'Add safe non-overwriting file handling / --dry-run',
            'Write unit and subprocess CLI tests',
        ),
    ),
    ProjectBlueprint(
        id='ai-app',
        title='AI / LLM Application Prototype',
        category='AI & Data',
        difficulty='Intermediate',
        summary='Build an AI-powered tool with structured prompts, strict API key protection, and explicit user-approved cloud calls.',
        when_to_choose='Best for study helpers, summarizers, code reviewers, and workflow assistants using OpenAI-compatible or local Ollama models.',
        prerequisites=(
            'Python 3.11+ or Node.js 20+',
            'Either a local Ollama model server OR a cloud API key (e.g., OpenRouter / OpenAI / Gemini)',
            'Understanding of prompt boundaries, token limits, and secret hygiene',
        ),
        starter_stack=(
            ('Model Transport', 'OpenAI-compatible REST (/v1/chat/completions) or Ollama', 'Swap between local and cloud models without rewriting app logic'),
            ('Validation', 'Structured JSON / schema checks', 'Parse and validate model outputs before acting on them'),
            ('Safety', 'User preview + timeouts + rate/size caps', 'Keep keys out of client code and bound context length'),
            ('Evaluation', 'Deterministic test fixtures', 'Test request payloads, error handling, and parsing offline'),
        ),
        structure=(
            'my-ai-app/\n'
            '  src/\n'
            '    prompts.py\n'
            '    client.py\n'
            '    schemas.py\n'
            '  tests/test_client.py\n'
            '  .env.example\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Define the user workflow before prompts', 'Decide what exact inputs the user provides, what stays local, and what structured output is needed.'),
            GuideStep('Build a clean model client wrapper', 'Set strict request timeouts, max token/character bounds, and clear error messages for 401/429/5xx.'),
            GuideStep('Treat model & document text as untrusted', 'Never execute shell commands or file actions straight from raw LLM output without explicit user review.'),
            GuideStep('Protect API keys & private text', 'Keep keys in server/native memory or .env only; never embed keys in browser JS or log payloads.'),
            GuideStep('Test offline with a local HTTP mock', 'Verify request formatting, cancellation, and malformed-response handling without burning API credits.'),
        ),
        pitfalls=(
            'Shipping an API key inside a client-side React bundle or committing it to Git history.',
            'Letting unbounded conversation history exceed context limits or blow up token costs.',
            'Trusting LLM-generated URLs, citations, or JSON without schema/link verification.',
        ),
        resources=(
            ResourceLink('OpenRouter API Documentation', 'https://openrouter.ai/docs/quickstart', 'Unified OpenAI-compatible API including free-tier model routing'),
            ResourceLink('Ollama Documentation', 'https://github.com/ollama/ollama/tree/main/docs', 'Running open-weight models locally on your own machine'),
            ResourceLink('Google Gemini API Docs', 'https://ai.google.dev/gemini-api/docs', 'Official Gemini API quickstart, structured outputs, and safety'),
            ResourceLink('OWASP Top 10 for LLM Applications', 'https://genai.owasp.org/llm-top-10/', 'Security risks: prompt injection, secret leakage, and unsafe output handling'),
        ),
        checklist=(
            'Create .env.example and ensure .env is in .gitignore',
            'Implement bounded context builder and request timeouts',
            'Add graceful handling for rate limits, offline state, and bad JSON',
            'Require explicit user review for sensitive actions or cloud sharing',
            'Write offline protocol tests using a local mock server',
        ),
    ),
    ProjectBlueprint(
        id='data-science',
        title='Data Analysis & ML Project',
        category='AI & Data',
        difficulty='Beginner-friendly',
        summary='Set up a reproducible Python data science or ML repository with clean scripts, notebooks, and clear data boundaries.',
        when_to_choose='Best for course capstones, hackathons, experiments, visualizations, and predictive modeling projects.',
        prerequisites=(
            'Python 3.11+ with venv',
            'JupyterLab or VS Code Jupyter extension',
            'Git with large raw datasets excluded via .gitignore',
        ),
        starter_stack=(
            ('Data & Arrays', 'pandas + NumPy', 'Tabular data cleaning, joins, and vectorized numerical work'),
            ('Visualization', 'Matplotlib / Seaborn', 'Reproducible charts saved cleanly to outputs/figures/'),
            ('Modeling', 'scikit-learn (or PyTorch)', 'Train/test splits, cross-validation, and baseline metrics'),
            ('Reproducibility', 'Pinned requirements.txt + src/ helpers', 'Move reusable cleaning code out of notebooks into Python modules'),
        ),
        structure=(
            'my-data-project/\n'
            '  data/ (gitignored raw files)\n'
            '  notebooks/01_explore.ipynb\n'
            '  src/features.py\n'
            '  outputs/figures/\n'
            '  requirements.txt\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Separate raw data from code', 'Keep data/raw read-only and gitignored so you never corrupt source files or bloat Git.'),
            GuideStep('Explore in a numbered notebook', 'Check missing values, distributions, duplicates, and target leakage in 01_explore.ipynb.'),
            GuideStep('Split train/test before scaling or fitting', 'Avoid data leakage by fitting scalers, encoders, and imputers only on training folds.'),
            GuideStep('Extract reusable functions to src/', 'Move finalized data-cleaning and feature code into src/ so notebooks stay short and readable.'),
            GuideStep('Document metrics and baseline', 'Compare against a simple baseline and save final charts and evaluation notes in README.md.'),
        ),
        pitfalls=(
            'Committing multi-hundred-MB CSV/Parquet datasets directly to Git.',
            'Fitting preprocessing on the entire dataset before train/test split (data leakage).',
            'Running notebook cells out of order without testing "Restart Kernel & Run All".',
        ),
        resources=(
            ResourceLink('pandas Getting Started', 'https://pandas.pydata.org/docs/getting_started/index.html', 'DataFrames, cleaning, grouping, and time series basics'),
            ResourceLink('scikit-learn User Guide', 'https://scikit-learn.org/stable/user_guide.html', 'Pipelines, validation, and model evaluation without leakage'),
            ResourceLink('Matplotlib Tutorials', 'https://matplotlib.org/stable/tutorials/index.html', 'Clear, publication-ready charts and layout control'),
        ),
        checklist=(
            'Create .venv, install pandas/matplotlib/scikit-learn, and pin requirements.txt',
            'Configure .gitignore to exclude large raw datasets and checkpoints',
            'Complete exploratory data audit and document data dictionary',
            'Build leak-free train/test pipeline with baseline comparison',
            'Verify notebooks run cleanly top-to-bottom after kernel restart',
        ),
    ),
    ProjectBlueprint(
        id='mobile-game',
        title='Mobile App or Indie Game Prototype',
        category='Mobile & Games',
        difficulty='Intermediate',
        summary='Start a cross-platform mobile app (Expo/React Native) or 2D/3D indie game (Godot) with a tight vertical slice.',
        when_to_choose='Best for hackathon mobile demos, iOS/Android student apps, or playable 2D/3D game prototypes.',
        prerequisites=(
            'Mobile path: Node.js LTS + Expo Go on a physical phone or Android/iOS simulator',
            'Game path: Godot 4 (lightweight single executable) or Python + Pygame / Three.js',
            'Git configured with platform build caches ignored',
        ),
        starter_stack=(
            ('Mobile Stack', 'React Native + Expo + TypeScript', 'One codebase for iOS & Android with fast live device reload'),
            ('Game Stack', 'Godot 4 (GDScript) or Three.js (Web 3D)', 'Scene tree, physics, input maps, and clean web/desktop exports'),
            ('Assets', 'Consistent resolution + attribution log', 'Track font/sprite/audio licenses in a THIRD_PARTY_LICENSES file'),
            ('Scope', 'One playable loop / vertical slice first', 'Finish core loop before adding menus, shops, or extra levels'),
        ),
        structure=(
            'my-prototype/\n'
            '  scenes/ or screens/\n'
            '  scripts/ or components/\n'
            '  assets/ (sprites, audio, fonts)\n'
            '  THIRD_PARTY_LICENSES.txt\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Define a 1-page core loop', 'Write down the exact 30-second loop a user or player repeats before building extra screens.'),
            GuideStep('Scaffold minimal template', 'Boot an Expo blank TypeScript app or a Godot single-scene project and test input immediately.'),
            GuideStep('Use placeholder shapes first', 'Verify movement, navigation, and state with simple boxes/text before polishing art.'),
            GuideStep('Track asset licenses as you add them', 'Record source and license for every downloaded font, sound, or icon right away.'),
            GuideStep('Test on target screen sizes', 'Check touch targets, safe areas, frame pacing, and pause/restart behavior on real hardware.'),
        ),
        pitfalls=(
            'Overscoping 20 levels or 15 screens before the core interaction feels good.',
            'Using copyrighted art/music without checking commercial or attribution licenses.',
            'Testing only in a huge desktop window instead of mobile aspect ratios or target devices.',
        ),
        resources=(
            ResourceLink('Expo Documentation', 'https://docs.expo.dev/', 'Quickest path to building and testing React Native apps on real phones'),
            ResourceLink('Godot Engine Documentation', 'https://docs.godotengine.org/en/stable/', 'Official 2D/3D game engine tutorials and GDScript reference'),
            ResourceLink('Three.js Documentation', 'https://threejs.org/docs/', 'Interactive 3D graphics in the browser with WebGL/WebGPU'),
        ),
        checklist=(
            'Write 1-paragraph core loop and target platform scope',
            'Boot minimal starter template and verify input/navigation',
            'Build playable/usable vertical slice with placeholder assets',
            'Log all third-party font/audio/art licenses',
            'Test build on target device/viewport and fix layout edge cases',
        ),
    ),
    ProjectBlueprint(
        id='embedded-iot',
        title='Embedded Systems & IoT Hardware',
        category='Hardware & Electrical',
        difficulty='Intermediate',
        summary='Build a sensor, automation, or microcontroller prototype using ESP32, Arduino, or Raspberry Pi Pico.',
        when_to_choose='Best for sensor nodes, smart home/lab monitors, wearable hardware, and microcontroller prototypes.',
        prerequisites=(
            'Microcontroller board (ESP32, Arduino Uno/Nano, or Raspberry Pi Pico) plus USB data cable',
            'Breadboard, jumper wires, multimeter, and 3.3V/5V-compatible sensors',
            'PlatformIO (VS Code), Arduino IDE 2, or MicroPython / Thonny installed',
        ),
        starter_stack=(
            ('Firmware', 'C/C++ (Arduino / PlatformIO) or MicroPython', 'Deterministic GPIO, I2C/SPI/UART sensor drivers, and Wi-Fi/BLE'),
            ('Testing', 'Serial Monitor + Multimeter / Logic probe', 'Check supply rails and voltage levels before powering sensors'),
            ('Simulation', 'Wokwi (optional browser sim)', 'Test wiring and logic before soldering physical boards'),
            ('Telemetry', 'Local CSV/Serial or MQTT over TLS', 'Never hardcode Wi-Fi passwords or tokens into committed code'),
        ),
        structure=(
            'my-iot-project/\n'
            '  src/main.cpp (or main.py)\n'
            '  include/pins.h\n'
            '  include/secrets.example.h\n'
            '  docs/wiring_diagram.md\n'
            '  platformio.ini\n'
            '  .gitignore'
        ),
        steps=(
            GuideStep('Verify voltage & current budget', 'Confirm whether your board uses 3.3V or 5V logic and never drive motors/relays straight from GPIO pins.'),
            GuideStep('Test blink + Serial output first', 'Flash a minimal heartbeat and Serial print before attaching sensors so USB drivers and port permissions are proven.', 'pio run --target upload'),
            GuideStep('Wire one sensor at a time', 'Connect one I2C/SPI/analog module, verify readings on Serial, and record pin assignments in include/pins.h.'),
            GuideStep('Keep credentials out of Git', 'Put Wi-Fi SSID/passwords in secrets.h (gitignored) and commit only secrets.example.h.'),
            GuideStep('Add watchdog & error recovery', 'Handle sensor disconnects, brownouts, and Wi-Fi reconnects cleanly without blocking forever.'),
        ),
        pitfalls=(
            'Connecting 5V outputs directly to a 3.3V ESP32/Pico GPIO pin without a level shifter.',
            'Using a charge-only USB cable that lacks data lines when trying to flash firmware.',
            'Committing Wi-Fi credentials or MQTT tokens into public repositories.',
        ),
        resources=(
            ResourceLink('PlatformIO Documentation', 'https://docs.platformio.org/en/latest/', 'Cross-platform embedded build system and library manager'),
            ResourceLink('Espressif ESP-IDF / ESP32 Docs', 'https://docs.espressif.com/', 'Official datasheets, pinouts, and SDK guides for ESP32 boards'),
            ResourceLink('Raspberry Pi Pico Documentation', 'https://www.raspberrypi.com/documentation/microcontrollers/', 'RP2040/RP2350 pinouts, C SDK, and MicroPython setup'),
            ResourceLink('Arduino Language & Docs', 'https://docs.arduino.cc/', 'Pin references, tutorials, and official board documentation'),
        ),
        checklist=(
            'Confirm board logic voltage (3.3V vs 5V) and current limits',
            'Flash minimal heartbeat & Serial Monitor check',
            'Document pin mapping in include/pins.h and wiring notes',
            'Bring up and calibrate each sensor individually',
            'Move Wi-Fi/API credentials into gitignored secrets file',
        ),
    ),
    ProjectBlueprint(
        id='pcb-hardware',
        title='Circuit Schematic & PCB Design',
        category='Hardware & Electrical',
        difficulty='Intermediate',
        summary='Design a manufacturable custom printed circuit board from schematic capture through DRC and Gerber export in KiCad.',
        when_to_choose='Best when moving a messy breadboard prototype onto a reliable, compact, repeatable custom PCB.',
        prerequisites=(
            'KiCad 8 installed locally',
            'Component datasheets downloaded for every IC, regulator, connector, and sensor',
            'Working breadboard or simulated circuit verified before layout',
        ),
        starter_stack=(
            ('EDA Tool', 'KiCad 8 (Schematic + PCBnew)', 'Free, open-source schematic capture, layout, 3D preview, and Gerber export'),
            ('Verification', 'ERC (Schematic) + DRC (PCB)', 'Catch floating pins, shorted nets, and clearance violations before fab'),
            ('Supply Chain', 'DigiKey / Mouser / LCSC', 'Verify footprint dimensions and part availability before routing'),
            ('Manufacturing', 'Gerber + Drill + BOM + Pick-and-Place', 'Standard fabrication package accepted by PCB fabs'),
        ),
        structure=(
            'my-pcb/\n'
            '  hardware/\n'
            '    my-pcb.kicad_pro\n'
            '    my-pcb.kicad_sch\n'
            '    my-pcb.kicad_pcb\n'
            '  datasheets/\n'
            '  production/ (Gerbers, BOM, CPL)\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Lock requirements & power rails', 'List input voltage, max current, connectors, mounting holes, and board dimensions first.'),
            GuideStep('Draw clean schematic & run ERC', 'Label power flags, decoupling capacitors (100 nF per IC VCC pin), and run Electrical Rules Check until zero errors.'),
            GuideStep('Assign & verify every footprint', 'Match pin numbering and physical pad geometry against the exact datasheet mechanical drawing.'),
            GuideStep('Place critical parts & route power first', 'Keep decoupling caps close to IC pins, use ground planes, and size power traces for current.'),
            GuideStep('Run DRC & inspect 3D/Gerber preview', 'Run Design Rules Check against your fab house limits and inspect exported Gerbers in a viewer before ordering.'),
        ),
        pitfalls=(
            'Mirroring a connector or SWD/UART header footprint (TX/RX swapped or backwards pin 1).',
            'Forgetting 100 nF decoupling capacitors or pull-up resistors on I2C/reset lines.',
            'Ordering boards without checking a 1:1 paper printout or 3D mechanical clearance.',
        ),
        resources=(
            ResourceLink('KiCad Official Documentation', 'https://docs.kicad.org/', 'Getting started, schematic capture, PCB layout, and Gerber export'),
            ResourceLink('DigiKey Reference & Calculators', 'https://www.digikey.com/en/resources/online-calculators', 'Trace width, voltage divider, and Ohm’s law calculators'),
            ResourceLink('SparkFun PCB & Soldering Guides', 'https://learn.sparkfun.com/tutorials', 'Practical hardware design, power, and soldering fundamentals'),
        ),
        checklist=(
            'Gather datasheets and lock power rails & board dimensions',
            'Complete schematic with decoupling caps and pass ERC',
            'Verify all component footprints and pinouts against datasheets',
            'Place components, route signals/power, and pour ground plane',
            'Pass DRC, inspect 3D/Gerbers, and export BOM + fabrication zip',
        ),
    ),
    ProjectBlueprint(
        id='robotics-mechatronics',
        title='Robotics & Mechatronics Prototype',
        category='Robotics & Mechanical',
        difficulty='Intermediate',
        summary='Integrate actuators, motor drivers, sensors, power electronics, and closed-loop control into a safe working robot.',
        when_to_choose='Best for autonomous rovers, robotic arms, drones, competition bots, and sensor-actuated mechanisms.',
        prerequisites=(
            'Dedicated battery/power supply with inline fuse and emergency power cutoff switch',
            'Motor driver / ESC rated above stall current (never power motors from microcontroller pins)',
            'Microcontroller or companion SBC (e.g., ESP32, Teensy, or Raspberry Pi + ROS 2)',
        ),
        starter_stack=(
            ('Control Loop', 'Python / C++ / ROS 2', 'Read sensors, compute PID/state machine, and output bounded motor commands'),
            ('Power & Safety', 'Fuse + Buck converter + Hardware E-stop', 'Separate noisy motor power from clean logic power'),
            ('Actuation', 'H-bridge / Stepper driver / Servo PWM', 'Calibrate deadbands, direction polarity, and end-stops'),
            ('Telemetry', 'Logged CSV / live plot', 'Tune PID gains safely with wheels off the ground first'),
        ),
        structure=(
            'my-robot/\n'
            '  firmware/\n'
            '  control/\n'
            '  cad/\n'
            '  wiring/power_budget.md\n'
            '  tests/\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Calculate power & stall-current budget', 'Sum peak stall currents for all motors plus logic rails and select wire gauge, fuse, and buck converter ratings.'),
            GuideStep('Test subsystems on the bench', 'Verify motor direction, encoder counts, and sensor signs independently with wheels elevated.'),
            GuideStep('Add software limits & failsafe timeout', 'Stop motors automatically if sensor packets or heartbeat commands stop arriving.'),
            GuideStep('Implement state machine & PID control', 'Start with P-only tuning at low speed, log target vs measured values, then add I/D carefully.'),
            GuideStep('Run integrated mechanical & battery tests', 'Check fastener threadlock, cable strain relief, and thermal limits under sustained load.'),
        ),
        pitfalls=(
            'Sharing one weak regulator for both high-current motors and the microcontroller (causing brownout resets).',
            'Testing full-speed closed-loop code on the floor without a physical kill switch or timeout failsafe.',
            'Ignoring encoder sign polarity, causing positive feedback runaway.',
        ),
        resources=(
            ResourceLink('ROS 2 Official Documentation', 'https://docs.ros.org/en/jazzy/', 'Robot operating system tutorials, topics, and control tools'),
            ResourceLink('FIRST / WPILib Control Guides', 'https://docs.wpilib.org/en/stable/docs/software/advanced-controls/index.html', 'Clear, practical explanations of PID, feedforward, and kinematics'),
            ResourceLink('Pololu Motor & Power Electronics Notes', 'https://www.pololu.com/docs', 'Motor driver wiring, flyback protection, and current sizing'),
        ),
        checklist=(
            'Complete power budget, wire sizing, fuse, and E-stop plan',
            'Bench-test sensors, encoders, and motor polarity safely',
            'Implement watchdog timeout and actuator safety limits',
            'Tune closed-loop control with logged telemetry',
            'Verify cable strain relief and run sustained load test',
        ),
    ),
    ProjectBlueprint(
        id='cad-mechanical',
        title='CAD & 3D-Printed Mechanical Design',
        category='Robotics & Mechanical',
        difficulty='Beginner-friendly',
        summary='Design parametric parts and assemblies in CAD with real manufacturing tolerances, fasteners, and print-ready exports.',
        when_to_choose='Best for enclosures, brackets, gearboxes, robotics chassis, and functional 3D-printed/laser-cut prototypes.',
        prerequisites=(
            'Digital calipers for measuring real hardware (screws, bearings, PCBs, motors)',
            'Parametric CAD tool (Onshape, FreeCAD, or Autodesk Fusion)',
            '3D slicer (PrusaSlicer, OrcaSlicer, or Bambu Studio) if 3D printing',
        ),
        starter_stack=(
            ('Parametric CAD', 'Onshape / FreeCAD / Fusion', 'Dimension-driven sketches and assemblies that update cleanly'),
            ('Fasteners & Hardware', 'M3/M4 screws, heat-set inserts, bearings', 'Design around standard off-the-shelf hardware'),
            ('Fabrication', 'STEP / 3MF / DXF exports', 'Keep STEP files for clean geometry alongside slicer 3MF'),
            ('Fit Testing', 'Small tolerance test coupons', 'Test hole clearances (e.g., +0.2 mm) before printing full assemblies'),
        ),
        structure=(
            'my-mechanical-design/\n'
            '  cad/ (native files + STEP exports)\n'
            '  drawings/ (key dimensions & tolerances)\n'
            '  print_profiles/\n'
            '  bom.csv\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Measure mating parts with calipers', 'Record exact hole patterns, PCB thickness, shaft diameters, and cable exit clearances before sketching.'),
            GuideStep('Use named parameters & fully constrained sketches', 'Drive wall thickness, hole diameter, and clearance variables from a parameter table so edits never break.'),
            GuideStep('Print small fit-check coupons first', 'Test press-fit bearing pockets and screw clearances on a 10-minute coupon before a 6-hour print.'),
            GuideStep('Check load paths & print orientation', 'Orient layer lines perpendicular to bending/shear loads and add fillets at sharp inside corners.'),
            GuideStep('Export versioned STEP/3MF & BOM', 'Document filament material, infill, wall loops, and fastener lengths in README.md and bom.csv.'),
        ),
        pitfalls=(
            'Modeling exact nominal sizes (e.g., 3.0 mm hole for an M3 screw) with zero manufacturing clearance.',
            'Ignoring tool access — placing screws where a hex driver cannot reach during assembly.',
            'Printing thin load-bearing tabs vertically where layer delamination happens easily.',
        ),
        resources=(
            ResourceLink('FreeCAD Official Documentation', 'https://wiki.freecad.org/Getting_started', 'Open-source parametric 3D CAD workbench tutorials'),
            ResourceLink('Onshape Learning Center', 'https://learn.onshape.com/', 'Cloud parametric CAD sketching, assemblies, and drawings'),
            ResourceLink('Prusa 3D Printing Design Guides', 'https://help.prusa3d.com/', 'Tolerances, layer orientation, strength, and slicer settings'),
        ),
        checklist=(
            'Measure real components and record critical dimensions',
            'Create parametric master sketch and assembly constraints',
            'Print and verify small tolerance/clearance test coupon',
            'Review tool clearance, fillets, and print layer orientation',
            'Export STEP/3MF files and finalize hardware BOM',
        ),
    ),
    ProjectBlueprint(
        id='civil-environmental',
        title='Civil, Structural & Environmental Analysis',
        category='Civil & Systems',
        difficulty='Intermediate',
        summary='Structure engineering calculations, GIS/hydrology data, and design checks with explicit units and reproducible verification.',
        when_to_choose='Best for beam/truss design checks, stormwater/watershed analysis, transportation studies, and engineering design reports.',
        prerequisites=(
            'Python 3.11+ (NumPy/SciPy/pandas) or verified engineering calculation workbook',
            'Optional: QGIS for spatial/watershed layers, or domain solvers (e.g., EPA SWMM / OpenSees)',
            'Applicable design codes, load factors, and site data sources noted upfront',
        ),
        starter_stack=(
            ('Calculations', 'Python (pint / NumPy) or auditable Excel/LibreOffice', 'Keep formulas transparent with explicit units on every variable'),
            ('Spatial / Site', 'QGIS + GeoJSON / DEM layers', 'Inspect elevation, slope, drainage area, and coordinate projections (CRS)'),
            ('Verification', 'Hand-calc sanity check + sensitivity test', 'Check equilibrium, mass balance, and limiting cases independently'),
            ('Deliverable', 'Structured calculation memo + figures', 'Log all assumptions, design codes, and safety factors clearly'),
        ),
        structure=(
            'my-engineering-study/\n'
            '  data/ (read-only site/survey inputs)\n'
            '  calcs/\n'
            '    assumptions.md\n'
            '    design_checks.py\n'
            '  figures/\n'
            '  report/\n'
            '  README.md'
        ),
        steps=(
            GuideStep('Lock coordinate system, units, and standards', 'Confirm SI vs US Customary units and map CRS/datum (e.g., NAD83 / WGS84) before combining datasets.'),
            GuideStep('Write an explicit assumptions & boundary log', 'Record load combinations, soil/material properties, Manning n / runoff coefficients, and references.'),
            GuideStep('Run a simplified hand calculation first', 'Compute an analytical estimate (e.g., tributary area or simple beam M=wL^2/8) before trusting software output.'),
            GuideStep('Verify conservation & equilibrium checks', 'Confirm reaction sums match applied loads or outflow volume matches inflow + storage change.'),
            GuideStep('Run sensitivity checks & document limits', 'Test +/-10-20% variation on uncertain parameters and state limitations clearly in the final memo.'),
        ),
        pitfalls=(
            'Mixing SI and US Customary units (or incompatible CRS projections in GIS) silently.',
            'Treating black-box simulation output as valid without an independent hand-calculation sanity check.',
            'Hiding magic constants inside spreadsheet cells without labels, units, or source citations.',
        ),
        resources=(
            ResourceLink('QGIS Official Documentation', 'https://docs.qgis.org/latest/en/docs/user_manual/', 'Open-source GIS mapping, DEM terrain, and watershed workflows'),
            ResourceLink('EPA SWMM Documentation', 'https://www.epa.gov/water-research/storm-water-management-model-swmm', 'Hydrologic and hydraulic stormwater runoff modeling manuals'),
            ResourceLink('NIST Guide for SI Units', 'https://www.nist.gov/pml/special-publication-811', 'Authoritative unit conversion factors and engineering notation'),
        ),
        checklist=(
            'Confirm unit system, CRS/datum, and applicable design standards',
            'Document design inputs, safety factors, and assumptions',
            'Complete independent hand-calculation sanity check',
            'Verify equilibrium / mass balance and sensitivity bounds',
            'Compile reproducible calculation memo and labeled figures',
        ),
    ),
)


def valid_https_url(value):
    if not isinstance(value, str):
        return ''
    cleaned = value.strip()
    if not cleaned or len(cleaned) > 500 or any(ord(ch) < 33 for ch in cleaned):
        return ''
    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return ''
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None or parsed.password is not None:
        return ''
    return cleaned


def blueprint_by_id(identity):
    return next((bp for bp in BLUEPRINTS if bp.id == identity), None)


def is_custom_project(project):
    return isinstance(project, dict) and project.get('blueprint_id') == CUSTOM_BLUEPRINT_ID


def filter_blueprints(category='All', query=''):
    words = query.casefold().split()
    results = []
    for bp in BLUEPRINTS:
        if category and category != 'All' and bp.category != category:
            continue
        if words:
            haystack = ' '.join([
                bp.title,
                bp.category,
                bp.difficulty,
                bp.summary,
                bp.when_to_choose,
                ' '.join(tool for _, tool, _ in bp.starter_stack),
                ' '.join(step.title for step in bp.steps),
            ]).casefold()
            if not all(word in haystack for word in words):
                continue
        results.append(bp)
    return results


def ensure_projects(data):
    projects = data.get('engineering_projects')
    if not isinstance(projects, list):
        projects = []
        data['engineering_projects'] = projects
    return projects


def create_project(data, blueprint_id, name, goal='', subject=None):
    bp = blueprint_by_id(blueprint_id)
    if bp is None:
        raise ValueError('Choose an engineering starter guide first.')
    clean_name = text(name, 100)
    clean_goal = ''
    if isinstance(goal, str) and goal.strip():
        clean_goal = text(goal, 300)
    if subject is not None:
        if not any(isinstance(s, dict) and s.get('id') == subject for s in data.get('subjects', [])):
            raise ValueError('Choose an available class.')
    now = datetime.now(timezone.utc).isoformat()
    checklist = [{'id': key(), 'text': item, 'done': False} for item in bp.checklist]
    project = {
        'id': key(),
        'blueprint_id': bp.id,
        'name': clean_name,
        'goal': clean_goal,
        'subject': subject,
        'notes': '',
        'checklist': checklist,
        'resources': [],
        'created_at': now,
        'updated_at': now,
    }
    ensure_projects(data).insert(0, project)
    return project


def create_custom_project(data, name, goal, guide_markdown, checklist_items=(), discipline='Software & Web', subject=None):
    clean_name = text(name, 100)
    clean_goal = text(goal, 300) if isinstance(goal, str) and goal.strip() else ''
    clean_guide = guide_markdown.strip()[:20000] if isinstance(guide_markdown, str) else ''
    if not clean_guide:
        raise ValueError('Generate or enter a project guide before saving.')
    if subject is not None:
        if not any(isinstance(s, dict) and s.get('id') == subject for s in data.get('subjects', [])):
            raise ValueError('Choose an available class.')
    steps = [text(item, 200) for item in checklist_items if isinstance(item, str) and item.strip()][:50]
    if not steps:
        steps = ['Confirm prerequisites and tools', 'Set up project workspace', 'Build and verify first milestone']
    now = datetime.now(timezone.utc).isoformat()
    project = {
        'id': key(),
        'blueprint_id': CUSTOM_BLUEPRINT_ID,
        'discipline': str(discipline)[:80],
        'name': clean_name,
        'goal': clean_goal,
        'subject': subject,
        'notes': clean_guide,
        'checklist': [{'id': key(), 'text': item, 'done': False} for item in steps],
        'resources': [],
        'created_at': now,
        'updated_at': now,
    }
    ensure_projects(data).insert(0, project)
    return project


def find_project(data, project_id):
    return next((p for p in ensure_projects(data) if isinstance(p, dict) and p.get('id') == project_id), None)


def delete_project(data, project_id):
    projects = ensure_projects(data)
    before = len(projects)
    data['engineering_projects'] = [p for p in projects if p.get('id') != project_id]
    return len(data['engineering_projects']) != before


def toggle_step(project, step_id):
    for step in project.get('checklist', []):
        if step.get('id') == step_id:
            step['done'] = not bool(step.get('done'))
            project['updated_at'] = datetime.now(timezone.utc).isoformat()
            return step['done']
    raise ValueError('Choose an existing checklist step.')


def add_step(project, step_text):
    clean = text(step_text, 200)
    steps = project.setdefault('checklist', [])
    if len(steps) >= 50:
        raise ValueError('Keep at most 50 checklist steps per project.')
    item = {'id': key(), 'text': clean, 'done': False}
    steps.append(item)
    project['updated_at'] = datetime.now(timezone.utc).isoformat()
    return item


def remove_step(project, step_id):
    steps = project.get('checklist', [])
    before = len(steps)
    project['checklist'] = [step for step in steps if step.get('id') != step_id]
    if len(project['checklist']) != before:
        project['updated_at'] = datetime.now(timezone.utc).isoformat()
        return True
    return False


def update_project_notes(project, notes):
    if not isinstance(notes, str) or len(notes) > 20000:
        raise ValueError('Project notes must stay under 20,000 characters.')
    project['notes'] = notes
    project['updated_at'] = datetime.now(timezone.utc).isoformat()


def add_custom_resource(project, label, url, note=''):
    clean_label = text(label, 120)
    clean_url = valid_https_url(url)
    if not clean_url:
        raise ValueError('Enter a valid https:// resource URL.')
    clean_note = note.strip()[:240] if isinstance(note, str) else ''
    resources = project.setdefault('resources', [])
    if len(resources) >= 30:
        raise ValueError('Keep at most 30 custom resources per project.')
    entry = {'id': key(), 'label': clean_label, 'url': clean_url, 'note': clean_note}
    resources.append(entry)
    project['updated_at'] = datetime.now(timezone.utc).isoformat()
    return entry


def project_progress(project):
    steps = project.get('checklist', [])
    done = sum(1 for step in steps if step.get('done'))
    return done, len(steps)


def format_guide_markdown(blueprint, project=None):
    if is_custom_project(project):
        lines = [
            f'# {project["name"]}',
            '',
            f'**Discipline:** {project.get("discipline") or "Custom AI guide"}',
        ]
        if project.get('goal'):
            lines.extend(['', f'**Project goal:** {project["goal"]}'])
        if project.get('notes', '').strip():
            lines.extend(['', '## Generated project guide & notes', project['notes'].strip()])
        lines.extend(['', '## Project checklist'])
        for item in project.get('checklist', []):
            mark = 'x' if item.get('done') else ' '
            lines.append(f'- [{mark}] {item["text"]}')
        if project.get('resources'):
            lines.extend(['', '## Saved project links'])
            for item in project['resources']:
                extra = f' — {item["note"]}' if item.get('note') else ''
                lines.append(f'- [{item["label"]}]({item["url"]}){extra}')
        return '\n'.join(lines) + '\n'
    lines = [
        f'# {project["name"] if project else blueprint.title}',
        '',
        f'**Blueprint:** {blueprint.title} ({blueprint.category} · {blueprint.difficulty})',
        '',
        blueprint.summary,
        '',
        f'**When to choose this:** {blueprint.when_to_choose}',
    ]
    if project and project.get('goal'):
        lines.extend(['', f'**Project goal:** {project["goal"]}'])
    lines.extend(['', '## Prerequisites'])
    lines.extend(f'- {item}' for item in blueprint.prerequisites)
    lines.extend(['', '## Recommended starter stack'])
    lines.extend(f'- **{layer}:** {tool} — {purpose}' for layer, tool, purpose in blueprint.starter_stack)
    lines.extend(['', '## Starter folder structure', '```text', blueprint.structure, '```', '', '## Step-by-step build guide'])
    for index, step in enumerate(blueprint.steps, 1):
        lines.append(f'{index}. **{step.title}** — {step.detail}')
        if step.command:
            lines.append(f'   - Command: `{step.command}`')
    lines.extend(['', '## Common pitfalls to avoid'])
    lines.extend(f'- {item}' for item in blueprint.pitfalls)
    lines.extend(['', '## Curated starter resources'])
    lines.extend(f'- [{item.label}]({item.url}) — {item.note}' for item in blueprint.resources)
    if project:
        lines.extend(['', '## Project checklist'])
        for item in project.get('checklist', []):
            mark = 'x' if item.get('done') else ' '
            lines.append(f'- [{mark}] {item["text"]}')
        if project.get('resources'):
            lines.extend(['', '## Saved project links'])
            for item in project['resources']:
                extra = f' — {item["note"]}' if item.get('note') else ''
                lines.append(f'- [{item["label"]}]({item["url"]}){extra}')
        if project.get('notes', '').strip():
            lines.extend(['', '## Project notes', project['notes'].strip()])
    return '\n'.join(lines) + '\n'


def build_custom_project_prompt(idea, discipline='Software & Web', constraints=''):
    clean_idea = idea.strip() if isinstance(idea, str) else ''
    if not clean_idea or len(clean_idea) > 2000:
        raise ValueError('Describe your project idea in 1 to 2,000 characters.')
    clean_discipline = discipline.strip()[:80] if isinstance(discipline, str) and discipline.strip() else 'Other / Interdisciplinary'
    clean_constraints = constraints.strip()[:600] if isinstance(constraints, str) else ''
    parts = [
        f'Create a practical, beginner-friendly engineering project guide for this {clean_discipline} project:',
        f'Project idea: {clean_idea}',
    ]
    if clean_constraints:
        parts.append(f'Tools, constraints, or timeline: {clean_constraints}')
    parts.append(
        'Organize the response clearly in Markdown with these sections:\n'
        '1. **Project Overview & MVP Scope** (what to build first vs later)\n'
        '2. **Prerequisites & Required Tools / Materials**\n'
        '3. **Recommended Stack / Architecture** (with brief reasoning)\n'
        '4. **Starter Folder / Design Structure**\n'
        '5. **Step-by-Step Build & Verification Guide**\n'
        '6. **Common Pitfalls & Safety / Security Checks**\n'
        '7. **Suggested Official Resources** (name the official docs/manuals only; never invent unverified URLs)\n'
        '8. **## Checklist** (5 to 8 concise `- [ ] ...` action items)'
    )
    return '\n\n'.join(parts)


def parse_ai_checklist(markdown_text):
    if not isinstance(markdown_text, str):
        return []
    items = []
    in_checklist = False
    for raw_line in markdown_text.splitlines():
        stripped = raw_line.strip()
        if re.match(r'^#{1,4}\s*.*checklist', stripped, re.IGNORECASE):
            in_checklist = True
            continue
        if in_checklist and re.match(r'^#{1,4}\s+', stripped):
            break
        checkbox = re.match(r'^(?:[-*+]|\d+[.)])\s*\[[ xX]\]\s+(.+)$', stripped)
        if checkbox:
            candidate = checkbox.group(1).strip()
        elif in_checklist:
            bullet = re.match(r'^(?:[-*+]|\d+[.)])\s+(.+)$', stripped)
            candidate = bullet.group(1).strip() if bullet else ''
        else:
            candidate = ''
        if candidate:
            cleaned = re.sub(r'\*\*(.+?)\*\*', r'\1', candidate)[:200].strip()
            if cleaned and cleaned not in items:
                items.append(cleaned)
        if len(items) >= 25:
            break
    return items


def build_engineering_prompt(blueprint, *, project=None, focus='kickoff', custom_question=''):
    if focus not in PROMPT_FOCUSES:
        focus = 'kickoff'
    title = project['name'] if project else blueprint.title
    if is_custom_project(project):
        parts = [
            f'Engineering assistant request ({PROMPT_FOCUSES[focus]}):',
            f'Project: {title}',
            f'Discipline: {project.get("discipline") or "Engineering"}',
        ]
    else:
        stack = ', '.join(f'{layer}: {tool}' for layer, tool, _ in blueprint.starter_stack)
        parts = [
            f'Engineering assistant request ({PROMPT_FOCUSES[focus]}):',
            f'Project: {title}',
            f'Blueprint: {blueprint.title} ({blueprint.category})',
            f'Starter stack: {stack}',
        ]
    if project and project.get('goal'):
        parts.append(f'Goal: {project["goal"]}')
    if project and project.get('checklist'):
        remaining = [step['text'] for step in project['checklist'] if not step.get('done')]
        if remaining:
            parts.append('Next open checklist items:\n- ' + '\n- '.join(remaining[:5]))
    if project and project.get('notes', '').strip():
        parts.append('Current project notes:\n' + project['notes'].strip()[:1200])
    focus_asks = {
        'kickoff': 'Help me break this project into concrete Day 1–Day 3 milestones, confirm prerequisites, and build the smallest working first version.',
        'architecture': 'Review this starter folder structure and stack choices. Suggest clean module boundaries, data flow, and anything I should simplify.',
        'resources': 'Recommend the key official docs, starter tools, and learning order I need to get productive quickly without installing bloat.',
        'debug': 'Walk me through a systematic checklist for diagnosing setup, dependency, or runtime issues on this stack.',
        'launch': 'Give me a pre-launch checklist covering tests, secret/env safety, build verification, and deployment steps.',
    }
    parts.append(focus_asks[focus])
    if custom_question and custom_question.strip():
        parts.append('Specific question:\n' + custom_question.strip()[:2000])
    return '\n\n'.join(parts)


def clean_projects(raw_list, unique_fn, refs_fn, valid_string, valid_name, valid_bool, valid_date):
    clean = []
    if not isinstance(raw_list, list) or len(raw_list) > 200:
        raise ValueError('Backup contains an invalid engineering projects list.')
    for item in raw_list:
        if not isinstance(item, dict):
            raise ValueError('Backup contains an invalid engineering project.')
        bp_id = valid_string(item.get('blueprint_id', ''), 80)
        if bp_id != CUSTOM_BLUEPRINT_ID and blueprint_by_id(bp_id) is None:
            raise ValueError('Backup references an unknown engineering blueprint.')
        checklist = []
        raw_steps = item.get('checklist', [])
        if not isinstance(raw_steps, list) or len(raw_steps) > 50:
            raise ValueError('Backup contains an invalid engineering checklist.')
        for step in raw_steps:
            if not isinstance(step, dict):
                raise ValueError('Invalid engineering checklist step.')
            checklist.append({
                'id': unique_fn(step.get('id')),
                'text': valid_name(step.get('text'), 200),
                'done': valid_bool(step.get('done', False)),
            })
        resources = []
        raw_resources = item.get('resources', [])
        if not isinstance(raw_resources, list) or len(raw_resources) > 30:
            raise ValueError('Backup contains invalid project resources.')
        for res in raw_resources:
            if not isinstance(res, dict):
                raise ValueError('Invalid project resource.')
            url = valid_https_url(res.get('url', ''))
            if not url:
                raise ValueError('Backup contains an invalid project resource URL.')
            resources.append({
                'id': unique_fn(res.get('id')),
                'label': valid_name(res.get('label'), 120),
                'url': url,
                'note': valid_string(res.get('note', ''), 240),
            })
        clean.append({
            'id': unique_fn(item.get('id')),
            'blueprint_id': bp_id,
            'discipline': valid_string(item.get('discipline', ''), 80),
            'name': valid_name(item.get('name'), 100),
            'goal': valid_string(item.get('goal', ''), 300),
            'notes': valid_string(item.get('notes', ''), 20000),
            'checklist': checklist,
            'resources': resources,
            'created_at': valid_date(item.get('created_at')),
            'updated_at': valid_date(item.get('updated_at')),
            **refs_fn({'subject': item.get('subject'), 'topic': None}),
        })
    return clean
