import { ArrowRight } from "lucide-react"
import Link from "next/link"

export function HeroSection() {
  return (
    <section className="mx-auto flex max-w-5xl flex-col items-center px-6 py-16 text-center lg:py-24">
      <h1 className="font-pixel text-4xl tracking-tight sm:text-6xl lg:text-7xl">
        See how the crowd reacts to earnings
      </h1>
      <p className="mt-5 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
        Start with an NSE earnings brief, explore competing trader reactions, and see how the market outcome compares.
      </p>
      <Link
        href="/earnings"
        className="mt-8 inline-flex items-center bg-foreground font-mono text-sm uppercase tracking-wider text-background"
      >
        <span className="flex h-10 w-10 items-center justify-center bg-[#ea580c]">
          <ArrowRight size={16} strokeWidth={2} aria-hidden="true" />
        </span>
        <span className="px-5 py-2.5">Explore earnings</span>
      </Link>
    </section>
  )
}
