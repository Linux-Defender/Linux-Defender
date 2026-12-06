import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import { satteri } from "@astrojs/markdown-satteri";
import starlight from "@astrojs/starlight";
import starlightBlog from "starlight-blog";
import tailwindcss from "@tailwindcss/vite";
import { mermaidSatteriPlugin } from "./scripts/mermaid-satteri.mjs";

export default defineConfig({
  site: "https://linux-defender.github.io",
  base: "/Linux-Defender",
  trailingSlash: "always",
  output: "static",
  compressHTML: true,
  markdown: {
    syntaxHighlight: {
      type: "shiki",
      excludeLangs: ["math", "mermaid"],
    },
    processor: satteri({
      hastPlugins: [mermaidSatteriPlugin],
    }),
  },
  integrations: [
    sitemap(),
    starlight({
      title: "Linux Defender Documentation",
      description: "Install, use, configure, and contribute to Linux Defender.",
      head: [
        {
          tag: "meta",
          attrs: {
            property: "og:image",
            content: "https://linux-defender.github.io/Linux-Defender/og-image.png",
          },
        },
        {
          tag: "meta",
          attrs: {
            name: "twitter:image",
            content: "https://linux-defender.github.io/Linux-Defender/og-image.png",
          },
        },
        {
          tag: "meta",
          attrs: {
            property: "og:image:alt",
            content: "Linux Defender security scanner preview",
          },
        },
        {
          tag: "meta",
          attrs: { property: "og:image:width", content: "1280" },
        },
        {
          tag: "meta",
          attrs: { property: "og:image:height", content: "640" },
        },
        {
          tag: "meta",
          attrs: { name: "twitter:card", content: "summary_large_image" },
        },
        {
          tag: "meta",
          attrs: {
            name: "twitter:image:alt",
            content: "Linux Defender security scanner preview",
          },
        },
        {
          tag: "script",
          content: `(function(){function sync(){var b=document.querySelector('button[data-open-modal]');if(!b)return;Array.prototype.slice.call(b.querySelectorAll('kbd')).forEach(function(k){k.setAttribute('aria-hidden','true')});}document.addEventListener('DOMContentLoaded',sync);document.addEventListener('astro:page-load',sync);if(document.readyState!=='loading')sync();setTimeout(sync,700);})();`,
        },
        // Keyboard access to horizontally scrolling code blocks and tables.
        { tag: "script", attrs: { src: "/scrollable-regions.js", defer: true } },
        // Feed readers and browsers discover the blog through the page head, so
        // pasting any docs URL is enough to offer the RSS subscription.
        {
          tag: "link",
          attrs: {
            rel: "alternate",
            type: "application/rss+xml",
            title: "Linux Defender blog",
            href: "https://linux-defender.github.io/Linux-Defender/blog/rss.xml",
          },
        },

      ],
      logo: {
        src: "./src/assets/logo.svg",
        alt: "Linux Defender",
      },
      social: [
        {
          icon: "github",
          label: "Linux Defender on GitHub",
          href: "https://github.com/Linux-Defender/Linux-Defender",
        },
      ],
      plugins: [
        starlightBlog({
          title: "Blog",
          prefix: "blog",
          rss: true,
          // The header link plus the home-page and docs-landing post lists are
          // the primary entry points; this keeps the tab-level link as well so
          // the blog never depends on one discovery path.
          navigation: "header-end",
          authors: {
            linuxdefender: {
              name: "Linux Defender",
              url: "https://github.com/Linux-Defender",
            },
          },
        }),
      ],
      components: {
        SocialIcons: "./src/components/StarlightSocialIcons.astro",
      },
      sidebar: [
        {
          label: "Start here",
          items: ["docs", "docs/download", "docs/installation", "docs/getting-started", "docs/troubleshooting"],
        },
        {
          label: "Guides",
          items: [
            "docs/guides/overview",
            "docs/guides/scanning",
            "docs/guides/profiles",
            "docs/guides/quarantine",
            "docs/guides/scheduling",
            "docs/guides/settings",
            "docs/guides/history",
            "docs/guides/statistics",
            "docs/guides/tray",
            "docs/guides/security-audit",
            "docs/guides/faq",
          ],
        },
        {
          label: "Reference",
          items: [
            "docs/reference/cli",
            "docs/reference/keyboard-shortcuts",
            "docs/reference/desktop-integrations",
            "docs/reference/configuration",
            "docs/reference/scan-backends",
            "docs/reference/release-notes",
            "docs/reference/changelog",
          ],
        },
        {
          label: "Contributing",
          items: [
            "docs/contributing/development",
            "docs/contributing/translating",
            "docs/contributing/signing",
            "docs/contributing/architecture",
            "docs/contributing/code-of-conduct",
            "docs/contributing/security",
          ],
        },
      ],
      tableOfContents: {
        minHeadingLevel: 2,
        maxHeadingLevel: 3,
      },
      markdown: {
        processedDirs: [".."],
      },
      customCss: ["./src/styles/starlight.css"],
      routeMiddleware: "./src/starlight-route-data.ts",
    }),
  ],
  vite: {
    plugins: [tailwindcss()],
  },
  build: {
    inlineStylesheets: "auto",
  },
});
