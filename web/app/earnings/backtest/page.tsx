import type { Metadata } from "next"
import Link from "next/link"
import { Footer } from "@/components/footer"
import { Navbar } from "@/components/navbar"
import report from "@/data/nse-earnings-batch.json"

export const metadata: Metadata = {
  title: "NSE earnings backtest demo | Crowd Signal",
  description: "See how the five-stock NSE earnings batch compares frozen directions against fictional 60-minute price moves.",
}

const modelNames = {
  always_flat: "Always flat",
  catalyst_only: "Catalyst only",
  crowd: "Crowd simulation",
} as const

const shortReason: Record<string, string> = {
  boundary_candle_missing: "Required candle missing",
  insufficient_session_time: "Less than 60 minutes left in the session",
  session_missing: "No eligible session",
  invalid_price: "Invalid price",
  source_unavailable_at_forecast: "Source published after forecast time",
  outside_watchlist: "Outside the watchlist",
  not_earnings: "Outside the earnings screen",
  missing_evidence: "Missing source or catalyst",
}

const sessionDate = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeZone: "Asia/Kolkata",
})

function signed(value: string | undefined, suffix: string) {
  if (value === undefined) return "Unavailable"
  const number = Number(value)
  return `${number > 0 ? "+" : ""}${number.toFixed(2)}${suffix}`
}

export default function EarningsBacktestPage() {
  const rollup = report.metrics.all
  const holdout = report.metrics.holdout

  return (
    <div className="min-h-screen dot-grid-bg">
      <Navbar />
      <main className="mx-auto max-w-6xl space-y-5 px-6 py-12">
        <header className="space-y-3">
          <Link href="/earnings" className="text-sm underline underline-offset-4">NSE earnings</Link>
          <h1 className="font-pixel text-4xl sm:text-5xl">NSE earnings backtest demo</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">
            Synthetic data only. This batch shows how we freeze a direction and check it 60 minutes later across five NSE symbols. The scores do not establish performance on real earnings.
          </p>
        </header>

        <section className="space-y-4 border border-foreground/20 bg-background/80 p-5">
          <h2 className="font-pixel text-2xl">Which cases could be scored?</h2>
          <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
            <div><dt>Eligible cases</dt><dd className="mt-1 text-xl font-semibold">{rollup.eligible}</dd></div>
            <div><dt>Scored</dt><dd className="mt-1 text-xl font-semibold">{rollup.scored}</dd></div>
            <div><dt>Outcome unavailable</dt><dd className="mt-1 text-xl font-semibold">{rollup.unavailable}</dd></div>
            <div><dt>Screened out</dt><dd className="mt-1 text-xl font-semibold">{report.screened_out.length}</dd></div>
          </dl>
          <p className="text-sm text-muted-foreground">
            Watchlist: {report.watchlist.join(", ")}. A matched benchmark move was available for {rollup.benchmark_scored} scored cases.
          </p>
        </section>

        <section className="space-y-4 border border-foreground/20 bg-background/80 p-5">
          <h2 className="font-pixel text-2xl">Same cases, three directions</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[340px] text-left text-sm">
              <thead className="border-b border-foreground/20"><tr><th scope="col" className="pb-2">Method</th><th scope="col" className="pb-2">All scored</th><th scope="col" className="pb-2">Holdout</th></tr></thead>
              <tbody>
                {Object.entries(modelNames).map(([key, label]) => {
                  const model = key as keyof typeof modelNames
                  const all = rollup.models[model]
                  const later = holdout.models[model]
                  return (
                    <tr key={model} className="border-b border-foreground/10">
                      <th scope="row" className="py-2 font-normal">{label}</th>
                      <td>{all.correct} / {all.total}</td>
                      <td>{later.correct} / {later.total}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p className="text-sm text-muted-foreground">
            Counts are correct directions out of scored events. Returns within ±{report.return_band_pct}% count as flat. The holdout includes forecasts from {report.holdout_start} onward, using India time. No model was fitted on this fixture.
          </p>
        </section>

        <section className="space-y-4 border border-foreground/20 bg-background/80 p-5">
          <h2 className="font-pixel text-2xl">Replay outcomes</h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[690px] text-left text-sm">
              <thead className="border-b border-foreground/20">
                <tr>
                  <th scope="col" className="p-2">Ticker</th><th scope="col" className="p-2">Forecast date (IST)</th>
                  <th scope="col" className="p-2">Catalyst</th><th scope="col" className="p-2">Crowd</th>
                  <th scope="col" className="p-2">60-minute outcome</th><th scope="col" className="p-2">vs. market</th>
                </tr>
              </thead>
              <tbody>
                {report.events.map((event) => (
                  <tr className="border-b border-foreground/10 align-top" key={event.forecast_id}>
                    <th scope="row" className="p-2 font-normal">{event.ticker}</th>
                    <td className="p-2">{sessionDate.format(new Date(event.forecast_at))}<span className="block text-xs text-muted-foreground">{event.cohort === "holdout" ? "Holdout" : "Earlier"}</span></td>
                    <td className="p-2 capitalize">{event.directions.catalyst_only}</td>
                    <td className="p-2 capitalize">{event.directions.crowd}</td>
                    <td className="p-2">{event.outcome.status === "scored"
                      ? <>{signed(event.outcome.return_pct, "%")} · {event.outcome.label}</>
                      : shortReason[event.outcome.reason ?? ""] ?? "Unavailable"}</td>
                    <td className="p-2">{signed(event.outcome.excess_return_pp, " pp")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-sm text-muted-foreground">The comparison subtracts the fictional market benchmark’s return over the same window. Missing benchmark data leaves the stock outcome usable.</p>
        </section>

        {report.screened_out.length ? (
          <section className="space-y-2 border border-foreground/20 bg-background/80 p-5">
            <h2 className="font-pixel text-2xl">Screened out</h2>
            <ul className="list-disc space-y-1 pl-5 text-sm">
              {report.screened_out.map((event) => <li key={event.event_id}>{event.ticker} · {shortReason[event.reason] ?? event.reason}</li>)}
            </ul>
          </section>
        ) : null}

        <p className="text-sm"><Link className="underline underline-offset-4" href="/earnings/infosys-example">See a single earnings replay</Link></p>
      </main>
      <Footer />
    </div>
  )
}
