import type { Metadata, Viewport } from 'next'
import { JetBrains_Mono } from 'next/font/google'
import { GeistPixelGrid } from 'geist/font/pixel'
import { Analytics } from '@vercel/analytics/react'
import Script from 'next/script'
import { ThemeProvider } from '@/components/theme-provider'

import './globals.css'

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-mono',
})

export const metadata: Metadata = {
  title: 'Crowd Signal | NSE Earnings and Crowd Simulation',
  description:
    'Explore an NSE earnings brief, compare simulated trader reactions, and see how the outcome is measured.',
  keywords: ['NSE earnings', 'market catalyst', 'crowd simulation', 'earnings replay'],
  authors: [{ name: 'Crowd Signal Team' }],
  creator: 'Crowd Signal Team',
  publisher: 'Crowd Signal Team',
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      'max-video-preview': -1,
      'max-image-preview': 'large',
      'max-snippet': -1,
    },
  },
  openGraph: {
    type: 'website',
    locale: 'en_IN',
    title: 'Crowd Signal | NSE Earnings and Crowd Simulation',
    description:
      'Read an NSE earnings brief and explore how different traders might react.',
    siteName: 'Crowd Signal',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Crowd Signal | NSE Earnings and Crowd Simulation',
    description:
      'Read an NSE earnings brief and explore how different traders might react.',
    creator: '@crowdsignal',
  },
  category: 'technology',
}

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#F2F1EA' },
    { media: '(prefers-color-scheme: dark)', color: '#111111' },
  ],
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" className={`${jetbrainsMono.variable} ${GeistPixelGrid.variable}`} suppressHydrationWarning>
      <body className="font-mono antialiased">
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
          {children}
        </ThemeProvider>
        <Analytics />
        <Script
          id="FlexiChat-config"
          strategy="afterInteractive"
          dangerouslySetInnerHTML={{
            __html: 'window.FlexiChatSettings={projectid:"6acf3f34173844001354d88a"};',
          }}
        />
        <Script
          id="FlexiChat-jssdk"
          src="https://flexichat.flexifunnels.com/widget/launch.js"
          strategy="afterInteractive"
        />
      </body>
    </html>
  )
}
