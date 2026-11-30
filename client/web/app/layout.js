import "./globals.css";
import { AuthProvider } from "../context/AuthContext";
import ServiceWorkerRegister from "../components/ServiceWorkerRegister";
import { LanguageProvider } from "../context/LanguageContext";

export const metadata = {
  title: "BhoomiAI",
  description: "Soil analytics and crop advice from a photo and lab values",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icons/icon-192.png", apple: "/icons/apple-touch-icon.png" },
  appleWebApp: { capable: true, title: "BhoomiAI", statusBarStyle: "default" },
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#2e7d4f",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <LanguageProvider>
          <AuthProvider>{children}</AuthProvider>
        </LanguageProvider>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
