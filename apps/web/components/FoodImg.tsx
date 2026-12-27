export default function FoodImg({ name, className = "h-32 w-full" }: { name: string; className?: string }) {
  const slug = name.toLowerCase().split(" (")[0].replaceAll(" ", "-");
  return <span className={`relative block shrink-0 overflow-hidden rounded-xl bg-gradient-to-br from-haldi/40 to-leaf/40 ${className}`}>
    <span className="absolute inset-0 grid place-items-center p-1 text-center text-xs font-semibold">{name}</span>
    <img alt={name} src={`/food/${slug}.jpg`} className="relative size-full object-cover transition hover:scale-105" onError={(e) => { e.currentTarget.style.display = "none"; }} />
  </span>;
}
