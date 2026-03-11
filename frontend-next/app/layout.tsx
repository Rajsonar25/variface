import type { Metadata } from "next";
import "./globals.css";
import RootProviders from "./RootProviders";

export const metadata: Metadata = {
  title: "Variface – Deepfake Detection Workspace",
  description: "AI-powered deepfake detection for images and videos",
  icons: {
    icon: "/favicon.ico",
    apple: "/logo.png",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <RootProviders>{children}</RootProviders>
      </body>
    </html>
  );
}
