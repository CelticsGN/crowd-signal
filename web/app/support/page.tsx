import Script from "next/script"

export default function SupportPage() {
  return (
    <main className="mx-auto min-h-screen max-w-3xl space-y-4 px-6 py-12">
      <a href="/" className="text-sm underline underline-offset-4">Back to Crowd Signal</a>
      <h1 className="font-pixel text-4xl">Crowd Signal support</h1>
      <p className="text-sm text-muted-foreground">
        Use the support chat when it loads. If it is unavailable, you can contact the project maintainer.
      </p>
      <a href="https://www.linkedin.com/in/nihaallp/" className="text-sm underline underline-offset-4">
        Contact the maintainer
      </a>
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
    </main>
  )
}
