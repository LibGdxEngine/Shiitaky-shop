import type { ProductCardData } from "../types";
import { ProductCard } from "../ui/ProductCard";

export function ProductGrid({ products }: { products: ProductCardData[] }) {
  return (
    <div className="grid">
      {products.map((product) => (
        <ProductCard key={product.id} product={product} />
      ))}
    </div>
  );
}
