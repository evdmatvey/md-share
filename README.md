# MDShare

Веб приложение для шаринга текста в .md формате

- `apps/web` — React 19 + Vite
- `apps/api` — NestJS + Prisma 7
- `packages/contracts` — общие Zod-схемы

## Требования

- Node.js 26.15.0 (см. `.nvmrc`)
- pnpm 12.29.0 (закреплён в `package.json`)
- Docker (Postgres)

## Быстрый старт

```bash
cp .env.example .env

pnpm install
docker compose up -d
pnpm --filter @md-share/api prisma:migrate
pnpm dev
```

Конфигурация — один файл `.env` в корне: Postgres (`POSTGRES_*`), API (`PORT`, `DATABASE_URL`, `CORS_ORIGIN`), web (`VITE_PORT`, `VITE_API_URL`).

## Команды

| Команда                                       | Что делает            |
| --------------------------------------------- | --------------------- |
| `pnpm dev`                                    | web + api параллельно |
| `pnpm dev:web`                                | Vite                  |
| `pnpm dev:api`                                | Nest watch            |
| `pnpm build`                                  | сборка всех пакетов   |
| `pnpm lint` / `pnpm format`                   | проверки              |
| `pnpm --filter @md-share/web fsd:lint`        | Steiger               |
| `pnpm --filter @md-share/api prisma:generate` | Prisma Client         |
| `pnpm --filter @md-share/api prisma:migrate`  | миграции              |

Отчёт об обновлениях и оставшихся уязвимостях: [DEPENDENCY-AUDIT.md](DEPENDENCY-AUDIT.md).

## Git hooks

Lefthook устанавливает pre-commit при `pnpm install`. Web и API проверяются
параллельно; внутри каждого приложения сначала выполняется Prettier, затем ESLint.
При изменениях в `apps/web/src` после них запускается Steiger для всего `src`.
Prettier и ESLint обрабатывают только staged-файлы подходящих расширений.

Для существующего клона с Husky один раз перед `pnpm install` проверьте
`git config --local --get core.hooksPath`. Если значение — `.husky/_`, выполните:

```bash
git config --local --unset core.hooksPath
pnpm install
```

Ручной запуск проверок: `pnpm exec lefthook run pre-commit`.
Повторная установка хуков: `pnpm exec lefthook install`.

Автоисправления добавляются в индекс вместе со всем содержимым обработанного
файла. При ошибке коммит блокируется, но внесённые исправления остаются для
просмотра и повторного коммита.
