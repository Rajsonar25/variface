"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";

function getPasswordStrength(pw: string) {
  let score = 0;
  if (pw.length >= 8) score++;
  if (pw.length >= 12) score++;
  if (/[A-Z]/.test(pw)) score++;
  if (/[0-9]/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;
  if (score <= 1) return { label: "Weak", color: "#ef4444", pct: 20 };
  if (score <= 2) return { label: "Fair", color: "#f59e0b", pct: 40 };
  if (score <= 3) return { label: "Good", color: "#3b82f6", pct: 60 };
  if (score <= 4) return { label: "Strong", color: "#22c55e", pct: 80 };
  return { label: "Very Strong", color: "#059669", pct: 100 };
}

export default function SignupPage() {
  const router = useRouter();
  const { signUpWithEmail, signInWithOAuth, user, loading } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [agreeTerms, setAgreeTerms] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Already logged in
  if (!loading && user) {
    router.replace("/analyze");
    return null;
  }

  const strength = getPasswordStrength(password);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");

    if (!fullName.trim()) { setError("Please enter your name"); return; }
    if (!email) { setError("Please enter your email"); return; }
    if (password.length < 8) { setError("Password must be at least 8 characters"); return; }
    if (password !== confirmPw) { setError("Passwords do not match"); return; }
    if (!agreeTerms) { setError("Please accept the terms and conditions"); return; }

    setSubmitting(true);
    try {
      const msg = await signUpWithEmail(email, password);
      setInfo(msg);
      if (msg.includes("Check your email")) {
        // Wait for confirmation
      } else {
        setTimeout(() => router.push("/analyze"), 800);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Sign up failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleOAuth(provider: "google" | "github") {
    try {
      await signInWithOAuth(provider);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "OAuth failed");
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4" style={{ background: "linear-gradient(135deg, #222831 0%, #393E46 100%)" }}>
      <div className="bg-white rounded-2xl shadow-2xl max-w-[900px] w-full overflow-hidden flex flex-col md:flex-row my-8">
        {/* Left branding panel */}
        <div className="md:w-[45%] text-white p-6 md:p-10 flex flex-col justify-center" style={{ background: "linear-gradient(135deg, #222831 0%, #00ADB5 100%)" }}>
          <div className="mb-4">
            <Image src="/logo.png" alt="Variface" width={1500} height={140} className="rounded-xl" />
          </div>
          <p className="opacity-95 text-sm leading-relaxed mb-6">
            Create your account and start detecting deepfakes in images and videos with AI-powered analysis.
          </p>
          <div className="space-y-3 text-sm opacity-90">
            <div className="flex items-center gap-3">
              <span className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-base">🖼️</span>
              Image &amp; Video Analysis
            </div>
            <div className="flex items-center gap-3">
              <span className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-base">🔍</span>
              Attention Heatmaps
            </div>
            <div className="flex items-center gap-3">
              <span className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-base">📊</span>
              Dashboard &amp; History
            </div>
            <div className="flex items-center gap-3">
              <span className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-base">🔒</span>
              Secure &amp; Private
            </div>
          </div>
        </div>

        {/* Right form panel */}
        <div className="md:w-[55%] p-6 md:p-8 flex flex-col justify-center">
          <h2 className="text-xl font-bold text-gray-800 mb-1">Create your account</h2>
          <p className="text-sm text-gray-500 mb-5">Get started for free — no credit card required</p>

          {/* Alerts */}
          {error && <div className="bg-red-50 text-red-800 border border-red-200 rounded-lg p-3 mb-4 text-sm">{error}</div>}
          {info && <div className="bg-green-50 text-green-800 border border-green-200 rounded-lg p-3 mb-4 text-sm">{info}</div>}

          {/* OAuth */}
          <div className="flex gap-3 mb-4">
            <button onClick={() => handleOAuth("google")} className="flex-1 py-3 px-4 border-2 border-gray-200 rounded-lg bg-white text-gray-700 font-medium flex items-center justify-center gap-2 hover:border-[#00ADB5] hover:bg-gray-50 hover:-translate-y-px transition-all text-sm">
              <svg viewBox="0 0 24 24" className="w-5 h-5">
                <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
              </svg>
              Google
            </button>
            <button onClick={() => handleOAuth("github")} className="flex-1 py-3 px-4 border-2 border-gray-200 rounded-lg bg-white text-gray-700 font-medium flex items-center justify-center gap-2 hover:border-[#00ADB5] hover:bg-gray-50 hover:-translate-y-px transition-all text-sm">
              <svg viewBox="0 0 24 24" fill="#333" className="w-5 h-5">
                <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0024 12c0-6.63-5.37-12-12-12z"/>
              </svg>
              GitHub
            </button>
          </div>

          <div className="flex items-center gap-4 my-4 text-gray-400 text-xs">
            <div className="flex-1 h-px bg-gray-200" />
            or use email
            <div className="flex-1 h-px bg-gray-200" />
          </div>

          {/* Signup Form */}
          <form onSubmit={handleSubmit}>
            {/* Name + Email side by side */}
            <div className="flex flex-col sm:flex-row gap-3 mb-4">
              <div className="flex-1">
                <label className="block font-semibold text-gray-700 text-sm mb-1">Full Name</label>
                <input type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="John Doe" autoComplete="name" required className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg text-base focus:outline-none focus:border-[#00ADB5] focus:ring-2 focus:ring-[#00ADB5]/10 transition-all" />
              </div>
              <div className="flex-1">
                <label className="block font-semibold text-gray-700 text-sm mb-1">Email</label>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg text-base focus:outline-none focus:border-[#00ADB5] focus:ring-2 focus:ring-[#00ADB5]/10 transition-all" />
              </div>
            </div>

            <div className="mb-1">
              <label className="block font-semibold text-gray-700 text-sm mb-1">Password</label>
              <div className="relative">
                <input type={showPw ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Create a strong password" autoComplete="new-password" required className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg text-base focus:outline-none focus:border-[#00ADB5] focus:ring-2 focus:ring-[#00ADB5]/10 transition-all pr-12" />
                <button type="button" onClick={() => setShowPw(!showPw)} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-[#00ADB5]">{showPw ? "🙈" : "👁️"}</button>
              </div>
            </div>

            {/* Password strength */}
            {password.length > 0 && (
              <div className="mb-4">
                <div className="h-1.5 rounded-full bg-gray-200 mt-2 overflow-hidden">
                  <div className="h-full rounded-full transition-all" style={{ width: `${strength.pct}%`, backgroundColor: strength.color }} />
                </div>
                <p className="text-xs mt-1" style={{ color: strength.color }}>Password strength: {strength.label}</p>
              </div>
            )}

            <div className="mb-4">
              <label className="block font-semibold text-gray-700 text-sm mb-1">Confirm Password</label>
              <div className="relative">
                <input type={showConfirmPw ? "text" : "password"} value={confirmPw} onChange={(e) => setConfirmPw(e.target.value)} placeholder="Re-enter your password" autoComplete="new-password" required className="w-full px-4 py-3 border-2 border-gray-200 rounded-lg text-base focus:outline-none focus:border-[#00ADB5] focus:ring-2 focus:ring-[#00ADB5]/10 transition-all pr-12" />
                <button type="button" onClick={() => setShowConfirmPw(!showConfirmPw)} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-[#00ADB5]">{showConfirmPw ? "🙈" : "👁️"}</button>
              </div>
              {confirmPw && confirmPw !== password && (
                <p className="text-xs text-red-500 mt-1">Passwords do not match</p>
              )}
            </div>

            <label className="flex items-start gap-2 mb-4 cursor-pointer text-sm text-gray-600">
              <input type="checkbox" checked={agreeTerms} onChange={(e) => setAgreeTerms(e.target.checked)} className="mt-0.5 w-4 h-4" />
              <span>I agree to the <a href="#" className="text-[#00ADB5] hover:underline">Terms of Service</a> and <a href="#" className="text-[#00ADB5] hover:underline">Privacy Policy</a></span>
            </label>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-lg font-semibold text-white text-base hover:-translate-y-0.5 hover:shadow-lg transition-all disabled:opacity-60 disabled:cursor-not-allowed disabled:transform-none"
              style={{ background: "#00ADB5" }}
            >
              {submitting ? "Creating Account..." : "Create Account"}
            </button>
          </form>

          <p className="text-center text-gray-500 text-sm mt-5 pt-5 border-t border-gray-200">
            Already have an account?{" "}
            <Link href="/login" className="text-[#00ADB5] font-semibold hover:underline">Sign in</Link>
          </p>
          <Link href="/" className="block text-center text-gray-500 text-sm mt-3 hover:text-[#00ADB5]">
            ← Back to home
          </Link>
        </div>
      </div>
    </div>
  );
}
