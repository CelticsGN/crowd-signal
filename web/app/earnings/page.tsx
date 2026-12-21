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
          Start by exploring a hypothetical earnings catalyst in the simulator.
        </p>
        <Link href="/simulate?ticker=INFY.NS&horizon=60" className="inline-flex bg-foreground px-4 py-2 font-mono text-sm text-background">
          Explore an Infosys scenario
        </Link>
      </main>
      <Footer />
    </div>
  )
}
