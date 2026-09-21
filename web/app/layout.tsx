import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { Nav } from "@/components/Nav";
import { StatusBanner, StatusFooter } from "@/components/SiteStatus";
import { themeBootScript } from "@/lib/theme";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: { default: "Family Dashboard", template: "%s · Family Dashboard" },
  description:
    "What listed companies filed today, how big it is for them, and whether the price already moved.",
  robots: { index: false, follow: false }, // private family tool
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#f6f1e7", // the cream canvas, so the phone's browser bar matches the page
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full`}
      suppressHydrationWarning // the boot script may stamp data-theme before React hydrates
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootScript }} />
      </head>
      <body className="flex min-h-full flex-col">
        <Nav />
        <StatusBanner />
        <main className="frame flex-1 pb-12 pt-6 sm:pt-9">{children}</main>
        <StatusFooter />
      </body>
    </html>
  );
}
