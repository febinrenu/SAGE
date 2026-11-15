# Third-party notices

Direct dependencies and their licences, as declared by each package at the pinned version. Transitive
dependencies are listed in `frontend/pnpm-lock.yaml` and resolved by pip from `requirements.txt`.
Nothing here is vendored into the repository; packages are installed from their registries.

## API (Python, `requirements.txt`)

| Package | Version | Licence |
|---|---|---|
| `Django` | 5.2.19 | BSD-3-Clause |
| `djangorestframework` | 3.18.3 | BSD-3-Clause |
| `drf-spectacular` | 0.30.0 | BSD-3-Clause |
| `dj-database-url` | 3.1.2 | BSD-3-Clause |
| `python-dotenv` | 1.2.4 | BSD-3-Clause |
| `pydantic` | 2.14.3 | MIT |
| `PyYAML` | 6.0.3 | MIT |
| `httpx` | 0.28.1 | BSD-3-Clause |
| `numpy` | 2.5.4 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| `beautifulsoup4` | 4.15.0 | MIT |
| `lxml` | 6.1.3 | BSD-3-Clause |
| `markdown-it-py` | 4.3.0 | MIT |
| `pypdf` | 7.1.0 | BSD-3-Clause |
| `fastembed` | 0.9.1 | Apache-2.0 |
| `gunicorn` | 27.0.1 | MIT |

## Models (downloaded into the API image at build time)

| Model | Used for | Licence |
|---|---|---|
| `BAAI/bge-small-en-v1.5` (via fastembed) | Passage and question embeddings | MIT |
| `Xenova/ms-marco-MiniLM-L-6-v2` (via fastembed) | Re-ranking retrieved passages | Apache-2.0 |

## Web app (Node, `frontend/package.json`)

| Package | Version | Licence | Use |
|---|---|---|---|
| `@phosphor-icons/react` | 2.1.10 | MIT | runtime |
| `@radix-ui/react-collapsible` | 1.2.1 | MIT | runtime |
| `@radix-ui/react-dialog` | 1.3.1 | MIT | runtime |
| `@radix-ui/react-popover` | 1.3.1 | MIT | runtime |
| `@radix-ui/react-tooltip` | 1.4.1 | MIT | runtime |
| `@react-three/fiber` | 9.8.2 | MIT | runtime |
| `@tanstack/react-query` | 5.107.1 | MIT | runtime |
| `@tanstack/react-table` | 8.21.3 | MIT | runtime |
| `@tanstack/react-virtual` | 3.14.26 | MIT | runtime |
| `cmdk` | 1.1.1 | MIT | runtime |
| `d3-scale` | 4.0.3 | ISC | runtime |
| `d3-shape` | 3.2.1 | ISC | runtime |
| `geist` | 1.9.2 | SIL OPEN FONT LICENSE | runtime |
| `gsap` | 3.15.1 | Standard 'no charge' license: https://gsap.com/standard-license. | runtime |
| `lenis` | 1.3.27 | MIT | runtime |
| `motion` | 14.14.0 | MIT | runtime |
| `next` | 16.4.6 | MIT | runtime |
| `openapi-fetch` | 0.17.0 | MIT | runtime |
| `react` | 19.3.0 | MIT | runtime |
| `react-dom` | 19.3.0 | MIT | runtime |
| `react-markdown` | 10.1.0 | MIT | runtime |
| `rehype-sanitize` | 6.0.0 | MIT | runtime |
| `remark-gfm` | 4.0.1 | MIT | runtime |
| `server-only` | 0.0.1 | MIT | runtime |
| `three` | 0.187.0 | MIT | runtime |
| `zod` | 4.6.7 | MIT | runtime |
| `@axe-core/playwright` | 4.14.0 | MPL-2.0 | development |
| `@playwright/test` | 1.65.1 | Apache-2.0 | development |
| `@tailwindcss/turbopack` | 4.3.3 | MIT | development |
| `@testing-library/jest-dom` | 7.0.1 | MIT | development |
| `@testing-library/react` | 16.3.3 | MIT | development |
| `@testing-library/user-event` | 14.6.10 | MIT | development |
| `@types/d3-scale` | 4.0.9 | MIT | development |
| `@types/d3-shape` | 3.2.0 | MIT | development |
| `@types/node` | 22.20.5 | MIT | development |
| `@types/react` | 19.3.0 | MIT | development |
| `@types/react-dom` | 19.3.0 | MIT | development |
| `@types/three` | 0.187.0 | MIT | development |
| `@vitejs/plugin-react` | 6.3.0 | MIT | development |
| `@vitest/coverage-v8` | 5.1.0 | MIT | development |
| `eslint` | 9.39.5 | MIT | development |
| `eslint-config-next` | 16.4.6 | MIT | development |
| `jsdom` | 31.0.1 | MIT | development |
| `openapi-typescript` | 7.13.0 | MIT | development |
| `tailwindcss` | 4.3.3 | MIT | development |
| `typescript` | 5.9.3 | Apache-2.0 | development |
| `vitest` | 5.1.0 | MIT | development |
| `yaml` | 2.9.1 | ISC | development |

GSAP is distributed under its own no-charge standard licence (https://gsap.com/standard-license), which
permits use in this project. The Geist fonts are under the SIL Open Font License 1.1.
