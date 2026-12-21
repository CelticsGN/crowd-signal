import Link from "next/link"
import { Navbar } from "@/components/navbar"
import { HeroSection } from "@/components/hero-section"
import { Footer } from "@/components/footer"

const steps = [
  ["Read the brief", "See what traders are watching and which details could change the story."],
  ["Explore the crowd", "Compare how retail bulls, bears, large traders, and algorithms might react."],
  ["Check the outcome", "Compare the scenario with the move over a clearly defined trading window."],
]

export default function Page() {
  return (
    <div className="min-h-screen dot-grid-bg">
      <Navbar />
      <main>
        <HeroSection />
        <section id="how-it-works" className="mx-auto max-w-6xl px-6 pb-16 lg:px-12">
          <h2 className="font-pixel text-3xl mb-5">How an earnings story works</h2>
          <div className="grid gap-4 md:grid-cols-3">
            {steps.map(([title, description]) => (
              <article key={title} className="border border-foreground/20 bg-background/80 p-5">
                <h3 className="font-mono font-semibold">{title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{description}</p>
              </article>
            ))}
          </div>
          <article className="mt-6 grid gap-4 border border-foreground/20 bg-background/80 p-5 sm:grid-cols-[1fr_auto] sm:items-center">
            <div>
              <h3 className="font-mono font-semibold">Try the Infosys replay</h3>
              <p className="mt-2 text-sm text-muted-foreground">
                Read a sample earnings brief, see how four trader groups reacted, and compare their lean with a fictional 60-minute price move.
              </p>
            </div>
            <Link href="/earnings/infosys-example" className="text-sm text-foreground underline underline-offset-4">Open the example</Link>
          </article>
          <p className="mt-5 text-sm text-muted-foreground">
            Have a different catalyst in mind?{" "}
            <Link href="/simulate" className="text-foreground underline underline-offset-4">Open the simulator</Link>.
          </p>
        </section>
      </main>
      <Footer />
    </div>
  )
}
