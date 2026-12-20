import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import { satteri } from "@astrojs/markdown-satteri";
import starlight from "@astrojs/starlight";
import starlightBlog from "starlight-blog";
import tailwindcss from "@tailwindcss/vite";
import { mermaidSatteriPlugin } from "./scripts/mermaid-satteri.mjs";

// starlight-blog builds the RSS channel <link> from `site` alone, so it drops
// the /Linux-Defender base and every reader resolves the feed against the
// wrong root. Feed items are correct; only the channel link needs the base.
function rssBasePathIntegration() {
  return {
    name: "rss-base-path",
    hooks: {
      "astro:build:done": async ({ dir, logger }) => {
        const { readFile, writeFile, readdir } = await import("node:fs/promises");
        const { join } = await import("node:path");
        const root = dir.pathname;
        const candidates = ["blog/rss.xml"];
        try {
          const archiveDir = await readdir(join(root, "blog", "rss"));
          for (const name of archiveDir) {
            if (name.endsWith(".xml")) candidates.push(`blog/rss/${name}`);
          }
        } catch {
          // No archive feeds yet; only the main feed needs rewriting.
        }
        let rewritten = 0;
        for (const relative of candidates) {
          const file = join(root, relative);
          let xml;
          try {
            xml = await readFile(file, "utf8");
          } catch {
            continue;
          }
          const fixed = xml.replace(/(<link>)(https:\/\/linux-defender\.github\.io)(\/?)(<\/link>)/g, "$1$2/Linux-Defender$4");
          if (fixed !== xml) {
            await writeFile(file, fixed);
            rewritten += 1;
          }
        }
        logger.info(`RSS channel links include the base path (${rewritten} feed(s) rewritten)`);
      },
    },
  };
}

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
    rssBasePathIntegration(),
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
        // The site is served from the /Linux-Defender base, so this URL needs it
        // too: a root-relative src 404s on every page of the deployed site.
        { tag: "script", attrs: { src: "/Linux-Defender/scrollable-regions.js", defer: true } },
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
        // starlight-blog adds this icon itself unless one is configured, and it
        // points at the raw feed. Point it at the reader page instead: a click
        // should land on posts, with the XML one link away for real readers.
        {
          icon: "rss",
          label: "Blog feed",
          href: "https://linux-defender.github.io/Linux-Defender/blog/feed/",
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
              url: "https://linux-defender.github.io/Linux-Defender/blog/authors/linux-defender/",
            },
          },
        }),
      ],
      components: {
        // Blog pages publish the comment thread's own term as <title>, so giscus
        // binds to one discussion instead of creating a second beside the seed.
        Head: "./src/components/Head.astro",
        SocialIcons: "./src/components/StarlightSocialIcons.astro",
        MarkdownContent: "./src/components/StarlightMarkdownContent.astro",
      },
      sidebar: [
        {
          label: "Start here",
          items: ["docs", "docs/download", "docs/installation", "docs/getting-started", "docs/troubleshooting"],
        },
        {
          label: "Guides",
          items: [
            "docs/guides/guide-index",
            "docs/guides/overview",
            "docs/guides/scanning",
            "docs/guides/profiles",
            "docs/guides/quarantine",
            "docs/guides/scheduling",
            "docs/guides/settings",
            "docs/guides/yara",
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
            "docs/reference/polkit",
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
