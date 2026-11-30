// Served at /manifest.webmanifest. Chrome uses it to offer "Install app" on Android and desktop.
export default function manifest() {
  return {
    name: "BhoomiAI",
    short_name: "BhoomiAI",
    description: "Soil analysis and crop advice from a photo and lab values",
    id: "/",
    start_url: "/analyze",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#eef2ea",
    theme_color: "#2e7d4f",
    categories: ["agriculture", "productivity"],
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "New analysis", short_name: "Analyze", url: "/analyze", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
      { name: "History", short_name: "History", url: "/history", icons: [{ src: "/icons/icon-192.png", sizes: "192x192" }] },
    ],
  };
}
