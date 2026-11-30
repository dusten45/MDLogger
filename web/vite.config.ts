import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";
import { VitePWA, type ManifestOptions } from "vite-plugin-pwa";
import { SITE_METADATA } from "./src/i18n/siteMetadata.ts";

const manifestBase: Partial<ManifestOptions> = {
    id: "/",
    short_name: "MDLogger",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#0F172A",
    theme_color: "#0F172A",
    orientation: "any",
    categories: ["games", "utilities"],
    icons: [
        { src: "/pwa-192x192.png", sizes: "192x192", type: "image/png", purpose: "any" },
        { src: "/pwa-512x512.png", sizes: "512x512", type: "image/png", purpose: "any" },
        { src: "/pwa-maskable-192x192.png", sizes: "192x192", type: "image/png", purpose: "maskable" },
        { src: "/pwa-maskable-512x512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
};

function localizedManifests(): Plugin {
    // All locales keep the existing app identity, scope and start URL.
    const manifests = new Map<string, string>(
        Object.entries(SITE_METADATA).map(([lang, { manifest, name, description }]) => [
            manifest,
            JSON.stringify({ ...manifestBase, name, description, lang }),
        ]),
    );
    return {
        name: "mdlogger-localized-manifests",
        generateBundle() {
            for (const [fileName, source] of manifests) {
                this.emitFile({ type: "asset", fileName, source });
            }
        },
        configureServer(server) {
            server.middlewares.use((request, response, next) => {
                const fileName = request.url?.split("?")[0].slice(1);
                const source = fileName ? manifests.get(fileName) : undefined;
                if (source === undefined) {
                    next();
                    return;
                }
                response.setHeader("Content-Type", "application/manifest+json; charset=utf-8");
                response.end(source);
            });
        },
    };
}

// https://vite.dev/config/
export default defineConfig({
    plugins: [
        react(),
        localizedManifests(),
        VitePWA({
            registerType: "prompt",
            includeAssets: [
                "favicon.ico",
                "icon-source.png",
                "apple-touch-icon.png",
                "pwa-*.png",
            ],
            manifest: false,
            workbox: {
                clientsClaim: true,
                globPatterns: [
                    "**/*.{js,css,html,ico,png,svg,woff2,webmanifest}",
                    "LICENSE.txt",
                    "third-party-notices.txt",
                    "licenses/**/*",
                ],
                runtimeCaching: [
                    {
                        // Supabase API 및 Auth 요청은 절대 캐시하지 않음 (Network-Only)
                        urlPattern: /^https:\/\/.*\.supabase\.co\/.*/i,
                        handler: "NetworkOnly",
                    },
                ],
                navigateFallback: "/index.html",
                navigateFallbackDenylist: [
                    /^\/auth\/callback/,
                    /^\/LICENSE\.txt$/,
                    /^\/third-party-notices\.txt$/,
                    /^\/licenses(?:\/|$)/,
                ],
            },
        }),
    ],
    build: {
        chunkSizeWarningLimit: 700,
    },
});
