import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Lock, Mail, Moon, Sun, User } from "lucide-react";
import { extractApiError } from "../api/client";
import InvexiaLogo from "../components/home/InvexiaLogo";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(fullName, email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(extractApiError(err, "Registration failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F6F7FB] px-4 dark:bg-[#080712]">
      <div className="w-full max-w-md rounded-2xl border border-[#E4E6F1] bg-white p-8 shadow-2xl dark:border-[#231F3D] dark:bg-[#100E20]">
        <div className="mb-6 flex items-center justify-between">
          <Link to="/" aria-label="Invexia Home">
            <InvexiaLogo />
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] text-[#141126] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#FBBF24]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        <h2 className="mb-1 text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
          Get started with ₹1,00,000.00
        </h2>
        <p className="mb-6 text-sm text-[#52506B] dark:text-[#A5A1C2]">
          Every account receives an atomic INR virtual ledger backed by MySQL 8.
        </p>

        {error && (
          <div className="mb-4 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
              Full Name
            </label>
            <div className="relative">
              <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89]" />
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Aarav Mehta"
                className="w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:bg-white focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white dark:focus:border-[#2DD4BF]"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
              Email Address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89]" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="trader@example.com"
                className="w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:bg-white focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white dark:focus:border-[#2DD4BF]"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
              Password (min 8 chars)
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89]" />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:bg-white focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white dark:focus:border-[#2DD4BF]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-2.5 text-sm font-bold text-white transition hover:brightness-110 disabled:opacity-50"
          >
            {submitting ? "Provisioning Account..." : "Create Account"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[#52506B] dark:text-[#A5A1C2]">
          Already registered?{" "}
          <Link to="/login" className="font-bold text-[#0F766E] hover:underline dark:text-[#2DD4BF]">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
