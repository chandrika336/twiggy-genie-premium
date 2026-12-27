import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "Twiggy Genie", description: "Order food by chatting" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;800&family=Mukta:wght@400;600&display=swap" />
      </head>
      <body>{children}</body>
    </html>
  );
}
