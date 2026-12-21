import type { Metadata } from "next"
import Link from "next/link"
import { Footer } from "@/components/footer"
import { Navbar } from "@/components/navbar"
import replay from "@/data/infosys-earnings-example.json"

export const metadata: Metadata = {
  title: "Infosys earnings replay | Crowd Signal",
  description: "A synthetic NSE earnings example with a brief, simulated trader reactions and a measured 60-minute outcome.",
}

const personas: Record<string, string> = {
  retail_bull: "Retail bull",
  retail_bear: "Retail bear",
  whale: "Large trader",
  algo: "Algorithmic trader",
}

const time = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
})

const date = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  dateStyle: "medium",
})

const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: replay.currency })

const simulationLink = `/simulate?${new URLSearchParams({ ticker: replay.ticker, catalyst: replay.catalyst, horizon: "60" })}`

export default function EarningsReplayPage() {
  const outcome = replay.outcome
  const move = Number(outcome.return_pct)
  const stance = replay.simulation.mean_stance
  const lean = stance > 0 ? "Bullish" : stance < 0 ? "Bearish" : "Neutral"
  const outcomeLink = "/earnings/infosys-example#outcome"

  return (
    <div className="min-h-screen dot-grid-bg">
      <Navbar />
      <main className="mx-auto max-w-4xl space-y-5 px-6 py-12">
        <header className="space-y-4">
          <Link href="/earnings" className="text-sm text-muted-foreground underline underline-offset-4">NSE earnings</Link>
          <h1 className="font-pixel text-4xl sm:text-5xl">{replay.company} earnings replay</h1>
          <p className="text-sm text-muted-foreground">
            {replay.ticker} · NSE · Synthetic example. The announcement and prices are fictional.
          </p>
          <a href="#outcome" className="inline-flex text-sm underline underline-offset-4">Jump to the outcome</a>
        </header>

        <section className="space-y-3 border border-foreground/20 bg-background/80 p-5 sm:p-6">
          <h2 className="font-pixel text-2xl">Before the release</h2>
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {replay.watch.map((question) => <li key={question}>{question}</li>)}
          </ul>
          <h3 className="pt-2 font-mono text-sm font-semibold">Where to verify a real release</h3>
          <ul className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
            {replay.research_links.map((source) => (
              <li key={source.url}><a className="underline underline-offset-4" href={source.url}>{source.label}</a></li>
            ))}
          </ul>
        </section>

        <section className="space-y-4 border border-foreground/20 bg-background/80 p-5 sm:p-6">
          <h2 className="font-pixel text-2xl">How the simulated crowd reacted</h2>
          <p className="text-sm">{replay.catalyst}</p>
          <dl className="grid grid-cols-2 gap-3 font-mono text-sm sm:grid-cols-4">
            {Object.entries(replay.simulation.persona_stances).map(([role, stance]) => (
              <div className="border border-foreground/15 p-3" key={role}>
                <dt>{personas[role] ?? role}</dt>
                <dd className="mt-2">{stance > 0 ? "+" : ""}{stance.toFixed(2)}</dd>
              </div>
            ))}
          </dl>
          <p className="text-sm text-muted-foreground">
            Stance runs from −1 (bearish) to +1 (bullish). This example uses the simulator’s keyword rules, with a fixed seed and no live news or narration.
          </p>
          <Link href={simulationLink} className="inline-flex border border-foreground/30 px-4 py-2 font-mono text-sm hover:bg-foreground/10">
            Try this catalyst in the simulator
          </Link>
        </section>

        <section id="outcome" className="space-y-4 border border-foreground/20 bg-background/80 p-5 sm:p-6">
          <h2 className="font-pixel text-2xl">What happened in the replay</h2>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div className="border border-foreground/15 p-3">
              <dt className="text-muted-foreground">Simulated crowd lean</dt>
              <dd className="mt-1 font-semibold">{lean} · {stance > 0 ? "+" : ""}{stance.toFixed(2)} stance</dd>
              <dd className="mt-1 text-muted-foreground">
                Frozen at {time.format(new Date(replay.forecast_at))} IST on {date.format(new Date(replay.forecast_at))}
              </dd>
            </div>
            <div className="border border-foreground/15 p-3">
              <dt className="text-muted-foreground">Measured move · Synthetic prices</dt>
              {outcome.status === "scored" ? (
                <>
                  <dd className="mt-1 font-semibold">{move > 0 ? "+" : ""}{move.toFixed(2)}% over 60 minutes</dd>
                  <dd className="mt-1 text-muted-foreground">
                    {money.format(Number(outcome.entry_price))} at {time.format(new Date(outcome.entry_at))} IST
                    {" → "}{money.format(Number(outcome.outcome_price))} at {time.format(new Date(outcome.outcome_at))} IST
                  </dd>
                </>
              ) : (
                <dd className="mt-1 font-semibold">Unavailable for this window</dd>
              )}
            </div>
          </dl>
          <p className="text-sm text-muted-foreground">
            The replay uses the next minute’s open and the close 60 minutes later. One fictional example cannot establish forecast accuracy.
          </p>
          <p className="text-sm"><a href={outcomeLink} className="underline underline-offset-4">Direct link to this outcome</a></p>
        </section>
      </main>
      <Footer />
    </div>
  )
}
