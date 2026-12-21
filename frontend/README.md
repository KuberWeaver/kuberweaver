# KuberWeaver Frontend

The KuberWeaver frontend is the operator-facing web application. It provides the foundation for managing and monitoring deployment plans through the KuberWeaver API.

The application is built with React, TypeScript and Vite.

## Tech Stack

- **React** – UI library.
- **TypeScript** – Static type checking.
- **Vite** – Development server and build tool.
- **ESLint** – Code quality and consistency.
- **npm** – Dependency management.

## Requirements

Make sure the following tools are installed:

- **Node.js 22 LTS** (22.12.0 or newer).
- **npm 10** or newer.

You can check your installed versions with:

```bash
node --version
npm --version
```

## Getting Started

### 1. Install dependencies

From the `frontend/` directory, run:

```bash
npm ci
```

This installs the dependencies defined in `package-lock.json`.

### 2. Start the development server

```bash
npm run dev
```

Vite starts the development server. Open the URL displayed in your terminal, usually:

```text
http://localhost:5173
```

The application supports hot module replacement (HMR), so changes are reflected automatically during development.

## Available Scripts

Run the following commands from the `frontend/` directory.

| Command | Description |
|---|---|
| `npm run dev` | Starts the development server. |
| `npm run lint` | Runs ESLint checks. |
| `npm run build` | Builds the application for production. |
| `npm run preview` | Previews the production build locally. |
| `npm run test` | Runs the frontend test suite (once configured). |

## Project Structure

```text
frontend/
├── public/             # Static public assets
├── src/
│   ├── assets/         # Application assets
│   ├── components/     # Reusable UI components
│   ├── App.tsx         # Root application component
│   ├── App.css         # Application styles
│   ├── index.css       # Global styles
│   └── main.tsx        # Application entry point
├── .nvmrc              # Node.js version
├── index.html          # HTML entry point
├── package.json        # Dependencies and scripts
├── package-lock.json   # Dependency lockfile
├── tsconfig.json       # TypeScript configuration
├── vite.config.ts      # Vite configuration
└── eslint.config.js    # ESLint configuration
```

## Code Quality

Before submitting changes, run:

```bash
npm run lint
npm run build
```

Both commands should complete successfully.

## Production Build

To generate an optimized production build:

```bash
npm run build
```

The generated files are placed in the `dist/` directory.

To preview the production build locally:

```bash
npm run preview
```

## Development Guidelines

- Use TypeScript for application code.
- Prefer reusable and maintainable React components.
- Keep components focused on a single responsibility.
- Follow the existing ESLint configuration.
- Do not commit generated files such as `node_modules/` or `dist/`.
- Keep `package-lock.json` committed to ensure reproducible dependency installations.
- Never commit secrets, credentials or environment-specific configuration.

## Backend Integration

The frontend is intended to communicate with the KuberWeaver backend through its public API.

The web application should use the API for deployment plan and status information rather than communicating directly with infrastructure providers.

Backend integration will be implemented as the API contracts and frontend features become available.