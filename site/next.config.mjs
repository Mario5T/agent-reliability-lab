/** Static export for GitHub Pages. The site is served from /<repo-name>/ there,
 *  so the deploy workflow sets NEXT_PUBLIC_BASE_PATH; local dev runs at the root. */
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || "";

const nextConfig = {
  output: "export",
  basePath,
  images: { unoptimized: true },
  trailingSlash: true,
};

export default nextConfig;
