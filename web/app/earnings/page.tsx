import Link from "next/link"
import { Navbar } from "@/components/navbar"
import { Footer } from "@/components/footer"

export default function EarningsPage() {
  return (
    <div className="min-h-screen dot-grid-bg">
      <Navbar />
      <main className="mx-auto min-h-[50vh] max-w-4xl space-y-5 px-6 py-12">
        <h1 className="font-pixel text-4xl tracking-tight">NSE earnings</h1>
        <p className="max-w-2xl text-muted-foreground">
          The initial watchlist is Reliance Industries, TCS, Infosys, HDFC Bank, and ICICI Bank.
          Start with the Infosys replay to see a brief, simulated reactions, and a measured outcome.
        </p>
        <div className="flex flex-wrap items-center gap-4">
          <Link href="/earnings/infosys-example" className="inline-flex bg-foreground px-4 py-2 font-mono text-sm text-background">
            Open the Infosys replay
          </Link>
          <Link href="/earnings/backtest" className="text-sm underline underline-offset-4">
            Open the five-stock backtest demo
          </Link>
        </div>
      </main>
      <Footer />
    </div>
  )
}
