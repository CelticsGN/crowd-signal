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
          The Infosys notebook compares verified filings. The replay and backtest show how the scoring works with fictional prices.
        </p>
        <div className="flex flex-wrap items-center gap-4">
          <Link href="/earnings/infosys" className="inline-flex bg-foreground px-4 py-2 font-mono text-sm text-background">
            Open the Infosys earnings brief
          </Link>
          <Link href="/earnings/infosys-example" className="text-sm underline underline-offset-4">
            See the synthetic replay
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
