import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "ModelOps Studio",
  description: "Enterprise Machine Learning Operations Platform",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
