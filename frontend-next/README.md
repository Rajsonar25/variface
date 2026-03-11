# Variface — Next.js Frontend

Modern React frontend for the Variface deepfake detection workspace.

## Quick Start

```bash
# 1. Install dependencies (first time only)
cd frontend-next
npm install

# 2. Start the development server
npm run dev
# → Opens at http://localhost:3000

# 3. Make sure the FastAPI backend is running on port 8000
#    (API calls are proxied via next.config.ts rewrites)
```

## Architecture

```
frontend-next/
├── app/                    # Next.js App Router pages
│   ├── layout.tsx          # Root layout (HTML shell)
│   ├── ClientShell.tsx     # Client-side providers + sidebar/header
│   ├── page.tsx            # "/" — Analyze page (image + video upload)
│   ├── dashboard/page.tsx  # "/dashboard" — History, reports, stats
│   └── settings/page.tsx   # "/settings" — UI preferences
├── components/             # Reusable UI components
│   ├── Sidebar.tsx         # Navigation sidebar
│   ├── Header.tsx          # Top header with API status
│   ├── UploadPanel.tsx     # Drag-and-drop upload with media type toggle
│   ├── DetectionResultPanel.tsx  # Image + Video result displays
│   ├── SettingsPanel.tsx   # Full settings UI with all options
│   ├── Toast.tsx           # Toast notification container
│   ├── ProgressBar.tsx     # Determinate + indeterminate progress bar
│   └── SkeletonLoader.tsx  # Skeleton loading placeholders
├── contexts/               # React contexts
│   ├── ToastContext.tsx     # Toast notification state
│   └── SettingsContext.tsx  # Settings + theme management
├── lib/                    # Utility modules
│   ├── api.ts              # API client (predictImage, predictVideo, etc.)
│   ├── settings.ts         # localStorage settings management
│   └── history.ts          # localStorage history management
└── next.config.ts          # API proxy rewrites to backend
```

## API Integration

The frontend proxies all API calls through Next.js rewrites:

| Frontend Path       | Backend Path                    |
|---------------------|---------------------------------|
| `/api/predict`      | `http://localhost:8000/api/predict`      |
| `/api/predict-video`| `http://localhost:8000/api/predict-video` |
| `/api/stats`        | `http://localhost:8000/api/stats`         |
| `/health`           | `http://localhost:8000/health`            |

No backend changes are required.

## Features

- **Skeleton loading** — Placeholder cards while processing
- **Toast notifications** — Success/error/info with auto-dismiss
- **Progress bars** — Upload progress + indeterminate processing
- **Optimistic UI** — Immediate file preview, processing state before API response
- **Dark mode** — System default, manual light/dark toggle
- **Accent colors** — Blue, purple, green, orange
- **Font sizes** — Small, medium, large
- **Sidebar layouts** — Expanded, collapsed, auto-hide (responsive)
- **View modes** — Grid or list for history
- **Privacy controls** — Blur media, hide filenames, clear local data
- **Responsive design** — Desktop, tablet, and mobile

## Additional Commands

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
