import type { StoreImage } from "../types";

/**
 * A plain `<img srcset>` over Django's WebP renditions (320/640/1024). It needs no JS and works
 * in server and client components; the Next image optimizer is deliberately not used (plan §3 D1).
 */
export function ResponsiveImage({
  image,
  sizes,
  alt,
  className,
  priority = false,
}: {
  image: StoreImage | null;
  sizes: string;
  /** Overrides the image's own alt text; pass "" for decorative images. */
  alt?: string;
  className?: string;
  /** The LCP image: loads eagerly with high fetch priority. Everything else is lazy. */
  priority?: boolean;
}) {
  if (!image) return null;
  const renditions = Object.entries(image.renditions)
    .map(([width, url]) => [Number(width), url] as const)
    .filter(([width]) => width > 0)
    .sort((a, b) => a[0] - b[0]);
  const src = image.renditions["640"] ?? renditions.at(-1)?.[1] ?? image.src;
  const ratio = image.width && image.height ? image.height / image.width : 1;
  const width = Math.min(image.width ?? 640, 640);

  return (
    // eslint-disable-next-line @next/next/no-img-element -- Django already serves sized WebP renditions.
    <img
      src={src}
      srcSet={renditions.length ? renditions.map(([w, url]) => `${url} ${w}w`).join(", ") : undefined}
      sizes={renditions.length ? sizes : undefined}
      alt={alt ?? image.alt}
      width={width}
      height={Math.round(width * ratio)}
      className={className}
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : undefined}
      decoding="async"
    />
  );
}
