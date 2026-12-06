/**
 * Version this site documents. `scripts/check-website-version.py` keeps it equal
 * to the workspace manifest, so the landing page, the install cards, and the
 * docs can never advertise different releases.
 */
export const DOCUMENTED_VERSION = "0.7.6";

const RELEASES_URL = "https://github.com/Linux-Defender/Linux-Defender/releases";
const LATEST_RELEASE_API =
  "https://api.github.com/repos/Linux-Defender/Linux-Defender/releases/latest";

export interface LatestRelease {
  tag: string;
  url: string;
}

const FALLBACK_RELEASE: LatestRelease = {
  tag: "Releases",
  url: RELEASES_URL,
};

export async function getLatestRelease(): Promise<LatestRelease> {
  try {
    const headers = new Headers({
      Accept: "application/vnd.github+json",
      "User-Agent": "linux-defender-website-build",
    });

    const token = process.env.GITHUB_TOKEN;
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(LATEST_RELEASE_API, {
      headers,
      signal: AbortSignal.timeout(5000),
    });

    if (!response.ok) {
      return FALLBACK_RELEASE;
    }

    const payload = (await response.json()) as {
      tag_name?: unknown;
      html_url?: unknown;
    };

    if (
      typeof payload.tag_name !== "string" ||
      typeof payload.html_url !== "string"
    ) {
      return FALLBACK_RELEASE;
    }

    return {
      tag: payload.tag_name,
      url: payload.html_url,
    };
  } catch {
    return FALLBACK_RELEASE;
  }
}