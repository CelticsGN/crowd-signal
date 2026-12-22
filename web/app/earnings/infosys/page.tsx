import type { Metadata } from "next"
import Link from "next/link"
import { z } from "zod"
import { Navbar } from "@/components/navbar"
import { Footer } from "@/components/footer"
import bundledBrief from "@/data/infosys-earnings-brief.json"

export const metadata: Metadata = {
  title: "Infosys earnings brief | Crowd Signal",
  description: "Compare the last two verified Infosys releases and explore possible crowd reactions.",
}

export const revalidate = 1800

const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000"
const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/)
const percent = z.string().regex(/^-?\d+(?:\.\d+)?$/)
const quarterSchema = z.object({
  fiscal_year: z.number().int(),
  quarter: z.number().int().min(1).max(4),
  release_date: isoDate,
  period_end: isoDate,
  revenue_usd_mn: z.number().int().positive(),
  revenue_growth_cc_yoy_pct: percent,
  operating_margin_pct: percent,
  guidance_fy: z.number().int(),
  revenue_guidance_low_pct: percent,
  revenue_guidance_high_pct: percent,
  margin_guidance_low_pct: percent,
  margin_guidance_high_pct: percent,
  issuer_url: z.string().startsWith("https://www.infosys.com/"),
  sec_url: z.string().startsWith("https://www.sec.gov/Archives/edgar/data/1067491/"),
})
const briefSchema = z.object({
  ticker: z.literal("INFY.NS"),
  current: quarterSchema,
  previous: quarterSchema,
})

async function latestBrief() {
  try {
    const response = await fetch(`${backend.replace(/\/$/, "")}/api/v1/earnings/infosys`, {
      next: { revalidate: 1800 },
      signal: AbortSignal.timeout(6500),
    })
    if (response.ok) {
      const payload = await response.json()
      const result = briefSchema.safeParse(payload.brief)
      if (result.success && result.data.current.period_end >= bundledBrief.current.period_end) {
        return { brief: result.data, status: payload.refresh_status }
      }
    }
  } catch {
    // The bundled verified snapshot keeps the page available during backend outages.
  }
  return { brief: bundledBrief, status: "bundled" }
}

const date = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" })
const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 })
const quarterLabel = (q: { quarter: number; fiscal_year: number }) => `Q${q.quarter} FY${q.fiscal_year}`
const rangeLabel = (low: string, high: string) => `${low}%–${high}%`

function changeWord(delta: number) {
  return delta > 0 ? "rose" : delta < 0 ? "fell" : "was unchanged"
}

export default async function InfosysEarningsPage() {
  const { brief: { current, previous }, status } = await latestBrief()
  const revenueDelta = current.revenue_usd_mn - previous.revenue_usd_mn
  const marginDelta = Number(current.operating_margin_pct) - Number(previous.operating_margin_pct)
  const guidanceCurrent = rangeLabel(current.revenue_guidance_low_pct, current.revenue_guidance_high_pct)
  const guidancePrevious = rangeLabel(previous.revenue_guidance_low_pct, previous.revenue_guidance_high_pct)
  const comparableGuidance = current.guidance_fy === previous.guidance_fy
  const catalyst = [
    `Infosys ${quarterLabel(current)} reported revenue of $${number.format(current.revenue_usd_mn)} million and operating margin of ${current.operating_margin_pct}%.`,
    `FY${current.guidance_fy} constant-currency revenue growth guidance is ${guidanceCurrent}.`,
    comparableGuidance ? `Previous guidance was ${guidancePrevious}.` : "",
  ].filter(Boolean).join(" ")
  const simulationLink = `/simulate?${new URLSearchParams({ ticker: "INFY.NS", catalyst, horizon: "60" })}`
  const revenueContext = revenueDelta === 0
    ? "Revenue was unchanged from the previous quarter."
    : `Revenue ${changeWord(revenueDelta)} by $${number.format(Math.abs(revenueDelta))} million from the previous quarter.`
  const marginContext = marginDelta === 0
    ? "Operating margin was unchanged."
    : `Operating margin ${changeWord(marginDelta)} by ${number.format(Math.abs(marginDelta))} percentage points.`
  const guidanceContext = comparableGuidance
    ? guidanceCurrent === guidancePrevious
      ? `Management kept FY${current.guidance_fy} revenue guidance at ${guidanceCurrent}.`
      : `Management changed FY${current.guidance_fy} revenue guidance from ${guidancePrevious} to ${guidanceCurrent}.`
    : `Management issued ${guidanceCurrent} revenue guidance for FY${current.guidance_fy}. The previous range was for a different fiscal year.`
  const metrics = [
    ["Reported revenue", `$${number.format(current.revenue_usd_mn)}m`, `$${number.format(previous.revenue_usd_mn)}m`],
    ["Revenue growth · year over year, constant currency", `${current.revenue_growth_cc_yoy_pct}%`, `${previous.revenue_growth_cc_yoy_pct}%`],
    ["Operating margin", `${current.operating_margin_pct}%`, `${previous.operating_margin_pct}%`],
    ["Full-year revenue growth guidance", `${guidanceCurrent} (FY${current.guidance_fy})`, `${guidancePrevious} (FY${previous.guidance_fy})`],
  ]

  return (
    <div className="min-h-screen dot-grid-bg">
      <Navbar />
      <main className="mx-auto max-w-4xl space-y-5 px-6 py-12">
        <header className="space-y-3">
          <Link href="/earnings" className="text-sm underline underline-offset-4">NSE earnings</Link>
          <h1 className="font-pixel text-4xl sm:text-5xl">Infosys earnings brief</h1>
          <p className="text-sm text-muted-foreground">
            Latest verified report · {quarterLabel(current)} · Published {date.format(new Date(current.release_date))}
          </p>
        </header>

        <section className="space-y-4 border border-foreground/20 bg-background/80 p-5 sm:p-6">
          <h2 className="font-pixel text-2xl">What changed</h2>
          <p className="text-sm">{guidanceContext} {revenueContext} {marginContext}</p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[390px] text-left text-sm">
              <thead className="border-b border-foreground/20">
                <tr>
                  <th scope="col" className="p-2">Reported figure</th>
                  <th scope="col" className="p-2">{quarterLabel(current)}</th>
                  <th scope="col" className="p-2">{quarterLabel(previous)}</th>
                </tr>
              </thead>
              <tbody>
                {metrics.map(([label, now, prior]) => (
                  <tr key={label} className="border-b border-foreground/10">
                    <th scope="row" className="p-2 font-normal">{label}</th>
                    <td className="p-2">{now}</td>
                    <td className="p-2 text-muted-foreground">{prior}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-sm text-muted-foreground">
            The figures above match in Infosys’s release and its SEC filing. The two copies come from the same issuer.
            If a new release can’t be verified, this page keeps the last verified quarter.
          </p>
          {status !== "verified" ? (
            <p className="text-sm text-muted-foreground">
              Automatic verification is currently unavailable or waiting for a check. Showing the saved verified report.
            </p>
          ) : null}
          <nav aria-label="Filing sources" className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
            <a href={current.issuer_url} className="underline underline-offset-4">Latest Infosys release (PDF)</a>
            <a href={current.sec_url} className="underline underline-offset-4">Latest SEC filing</a>
            <a href={previous.issuer_url} className="underline underline-offset-4">Previous Infosys release (PDF)</a>
            <a href={previous.sec_url} className="underline underline-offset-4">Previous SEC filing</a>
          </nav>
        </section>

        <section className="space-y-3 border border-foreground/20 bg-background/80 p-5 sm:p-6">
          <h2 className="font-pixel text-2xl">Explore possible reactions</h2>
          <p className="text-sm text-muted-foreground">
            A trader focused on the quarter might give more weight to reported revenue and margin.
            A trader focused on the outlook might give more weight to management’s full-year range.
            Use the simulator to explore how those perspectives could differ.
          </p>
          <Link href={simulationLink} className="inline-flex border border-foreground/30 px-4 py-2 font-mono text-sm hover:bg-foreground/10">
            Try this release in the simulator
          </Link>
        </section>
      </main>
      <Footer />
    </div>
  )
}
