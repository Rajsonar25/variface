"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";

export default function AuthCallbackPage() {
  const router = useRouter();
  const { session, loading } = useAuth();
  const [error, setError] = useState("");

  useEffect(() => {
    if (loading) return;

    if (session) {
      // Auth succeeded — redirect to app
      router.replace("/analyze");
      return;
    }

    // Give the listener up to 3 s to pick up the session from the URL hash
    const timer = setTimeout(() => {
      if (!session) {
        setError("No session found after OAuth callback.");
      }
    }, 3000);

    return () => clearTimeout(timer);
  }, [session, loading, router]);

  return (
    <div className="min-h-screen flex items-center justify-center text-white" style={{ background: "linear-gradient(135deg, #222831 0%, #393E46 100%)" }}>
      <div className="text-center p-8">
        {!error ? (
          <>
            <div className="w-12 h-12 border-4 border-white/30 border-t-white rounded-full animate-spin mx-auto mb-6" />
            <h2 className="text-xl font-bold mb-2">Authenticating...</h2>
            <p className="opacity-90">Please wait while we sign you in.</p>
          </>
        ) : (
          <>
            <h2 className="text-xl font-bold mb-2">Authentication Failed</h2>
            <p className="opacity-90 mb-6">{error}</p>
            <div className="bg-white/15 rounded-xl p-6 max-w-sm mx-auto">
              <p className="mb-3">Please try again or use email login.</p>
              <a href="/login" className="text-white font-semibold underline">Back to Login</a>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
