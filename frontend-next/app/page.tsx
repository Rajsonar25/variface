import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Variface – AI-Powered Deepfake Detection",
};

export default function LandingPage() {
  return (
    <div className="min-h-screen text-white" style={{ background: "linear-gradient(135deg, #222831 0%, #393E46 100%)" }}>
      {/* Navbar */}
      <nav className="flex justify-between items-center px-[5%] py-4 sm:py-6 sticky top-0 z-50" style={{ background: "rgba(34,40,49,0.85)", backdropFilter: "blur(10px)" }}>
        <div>
          <Image src="/logo.png" alt="Variface" width={48} height={48} className="rounded-lg h-10 sm:h-12 w-auto object-contain" />
        </div>
        <div className="flex gap-2 sm:gap-4">
          <Link href="/login" className="px-4 sm:px-6 py-2 sm:py-3 rounded-lg font-semibold border-2 border-white text-white hover:bg-[#EEEEEE] hover:text-[#222831] transition-all text-center text-sm sm:text-base">
            Login
          </Link>
          <Link href="/signup" className="px-4 sm:px-6 py-2 sm:py-3 rounded-lg font-semibold bg-[#00ADB5] text-white hover:bg-[#00959c] hover:-translate-y-0.5 hover:shadow-xl transition-all text-center text-sm sm:text-base">
            Sign Up
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="text-center py-12 sm:py-24 px-[5%] max-w-[1200px] mx-auto">
        <h1 className="text-3xl sm:text-4xl md:text-5xl font-bold mb-4 sm:mb-6 leading-tight">Detect Deepfakes in Images &amp; Videos</h1>
        <p className="text-base sm:text-lg md:text-xl mb-8 sm:mb-10 opacity-95 max-w-[700px] mx-auto">
          Upload an image or video and let our EfficientNet-B0 model identify manipulated faces. Get confidence scores, attention heatmaps, and a full analysis history — all in one place.
        </p>
        <div className="flex gap-3 sm:gap-4 justify-center flex-wrap">
          <Link href="/signup" className="px-6 sm:px-8 py-3 sm:py-4 rounded-lg font-semibold text-base sm:text-lg bg-[#00ADB5] text-white hover:bg-[#00959c] hover:-translate-y-0.5 hover:shadow-xl transition-all">
            Get Started Free
          </Link>
          <Link href="/analyze" className="px-6 sm:px-8 py-3 sm:py-4 rounded-lg font-semibold text-base sm:text-lg border-2 border-white text-white hover:bg-[#EEEEEE] hover:text-[#222831] transition-all">
            Try It Now
          </Link>
        </div>
      </section>

      {/* Features */}
      <section className="py-10 sm:py-16 px-[5%]" style={{ background: "rgba(0,173,181,0.1)", backdropFilter: "blur(10px)" }}>
        <div className="max-w-[1200px] mx-auto">
          <h2 className="text-2xl sm:text-3xl md:text-4xl font-bold text-center mb-8 sm:mb-12">What Variface Offers</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-8">
            {[
              { icon: "🖼️", title: "Image Detection", desc: "Upload JPG, PNG, or BMP images and get an instant Real or Fake verdict with a confidence percentage." },
              { icon: "🎥", title: "Video Detection", desc: "Analyze video files frame-by-frame. The model extracts faces from each frame and aggregates the results." },
              { icon: "🔍", title: "Attention Heatmaps", desc: "Toggle heatmap mode to see which regions of the face the model focused on when making its prediction." },
              { icon: "📊", title: "Dashboard & Stats", desc: "View your total scans, accuracy breakdown, and recent activity at a glance on a personalized dashboard." },
              { icon: "📁", title: "Analysis History", desc: "Every analysis is saved to your account. Browse, search, or delete past results anytime from the history page." },
              { icon: "🔒", title: "Secure Auth", desc: "Sign in with Google, GitHub, or email. All sessions are JWT-protected and your data stays private with Supabase RLS." },
            ].map((f) => (
              <div key={f.title} className="rounded-xl p-5 sm:p-8 hover:-translate-y-1 hover:shadow-2xl transition-all" style={{ background: "rgba(255,255,255,0.08)", backdropFilter: "blur(10px)" }}>
                <span className="text-4xl sm:text-5xl block mb-3 sm:mb-4">{f.icon}</span>
                <h3 className="text-xl font-bold mb-3">{f.title}</h3>
                <p className="opacity-90 leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="py-10 sm:py-16 px-[5%] max-w-[1200px] mx-auto">
        <h2 className="text-2xl sm:text-3xl md:text-4xl font-bold text-center mb-8 sm:mb-12">How It Works</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-8">
          {[
            { num: 1, title: "Upload", desc: "Drag and drop an image or video, or click to browse. Images up to 10 MB and common video formats are supported." },
            { num: 2, title: "AI Analysis", desc: "Our EfficientNet-B0 model detects faces, then classifies each one as real or fake with a confidence score." },
            { num: 3, title: "Review Results", desc: "See the verdict, confidence percentage, and optionally an attention heatmap highlighting key facial regions." },
            { num: 4, title: "Track History", desc: "Results are saved to your account automatically. Revisit past analyses from the dashboard or history page." },
          ].map((s) => (
            <div key={s.num} className="text-center">
              <div className="w-[60px] h-[60px] bg-[#00ADB5] text-white rounded-full flex items-center justify-center text-xl font-bold mx-auto mb-4">
                {s.num}
              </div>
              <h3 className="text-lg font-bold mb-3">{s.title}</h3>
              <p className="opacity-90 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Tech Stack */}
      <section className="py-10 sm:py-16 px-[5%]" style={{ background: "rgba(0,173,181,0.1)", backdropFilter: "blur(10px)" }}>
        <div className="max-w-[1200px] mx-auto text-center">
          <h2 className="text-2xl sm:text-3xl md:text-4xl font-bold mb-8 sm:mb-12">Under the Hood</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-6">
            {[
              { label: "PyTorch", sub: "Model Training" },
              { label: "EfficientNet-B0", sub: "Backbone" },
              { label: "FastAPI", sub: "Backend API" },
              { label: "Next.js", sub: "Frontend" },
              { label: "Supabase", sub: "Auth & Database" },
              { label: "OpenCV", sub: "Face Detection" },
            ].map((t) => (
              <div key={t.label} className="rounded-xl p-4" style={{ background: "rgba(255,255,255,0.08)" }}>
                <p className="font-bold text-[#00ADB5]">{t.label}</p>
                <p className="text-xs opacity-70 mt-1">{t.sub}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="text-center py-10 sm:py-16 px-[5%]">
        <h2 className="text-2xl sm:text-3xl md:text-4xl font-bold mb-4 sm:mb-6">Ready to Try It?</h2>
        <p className="text-base sm:text-xl mb-6 sm:mb-8 opacity-95">Create an account in seconds and start analyzing images and videos for free.</p>
        <Link href="/signup" className="px-8 sm:px-10 py-3 sm:py-4 rounded-lg font-semibold text-base sm:text-lg bg-[#00ADB5] text-white hover:bg-[#00959c] hover:-translate-y-0.5 hover:shadow-xl transition-all inline-block">
          Create Free Account
        </Link>
      </section>

      {/* Footer */}
      <footer className="py-8 px-[5%] text-center" style={{ background: "rgba(0,0,0,0.2)" }}>
        <div className="flex items-center justify-center mb-2">
          <Image src="/logo.png" alt="Variface" width={36} height={36} className="rounded" />
        </div>
        <p className="opacity-80">&copy; 2026 Variface. All rights reserved.</p>
        <p className="mt-2 text-sm opacity-80">
          Built with Next.js, FastAPI &amp; PyTorch
        </p>
      </footer>
    </div>
  );
}
