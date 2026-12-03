import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Lock,
  Mail,
  Phone,
  ShieldCheck,
  User,
  X,
} from "lucide-react";
import { extractApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import InvexiaLogo from "./InvexiaLogo";

export default function AuthOnboardingModal({
  isOpen,
  initialMode = "register",
  initialPhone = "",
  onClose,
}) {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState(initialMode);
  const [step, setStep] = useState("phone");
  const [phone, setPhone] = useState(initialPhone);
  const [otpDigits, setOtpDigits] = useState(["", "", "", "", "", ""]);
  const [otpTimer, setOtpTimer] = useState(30);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setMode(initialMode);
    setPhone(initialPhone || "");
    setError("");
    setOtpDigits(["", "", "", "", "", ""]);
    if (initialPhone && /^\d{10}$/.test(initialPhone)) {
      setStep("otp");
      setOtpTimer(30);
    } else if (initialMode === "login") {
      setStep("credentials");
    } else {
      setStep("phone");
    }
  }, [isOpen, initialMode, initialPhone]);

  useEffect(() => {
    if (!isOpen || step !== "otp" || otpTimer <= 0) return;
    const t = window.setTimeout(() => setOtpTimer((prev) => prev - 1), 1000);
    return () => window.clearTimeout(t);
  }, [isOpen, step, otpTimer]);

  if (!isOpen) return null;

  const handleSendOtp = (e) => {
    e.preventDefault();
    setError("");
    if (!/^[6-9]\d{9}$/.test(phone)) {
      setError("Enter a valid 10-digit Indian mobile number.");
      return;
    }
    setOtpTimer(30);
    setStep("otp");
  };

  const handleOtpChange = (index, val) => {
    const clean = val.replace(/\D/g, "").slice(-1);
    const next = [...otpDigits];
    next[index] = clean;
    setOtpDigits(next);
    if (clean && index < 5) {
      document.getElementById(`otp-digit-${index + 1}`)?.focus();
    }
  };

  const handleVerifyOtp = (e) => {
    e.preventDefault();
    setError("");
    if (otpDigits.join("") !== "123456") {
      setError("Invalid OTP. Enter simulated verification code 123456.");
      return;
    }
    setStep("credentials");
  };

  const handleSubmitCredentials = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(fullName, email, password);
      }
      onClose();
      navigate("/dashboard");
    } catch (err) {
      setError(
        extractApiError(
          err,
          mode === "login" ? "Unable to sign in." : "Account setup failed."
        )
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#080712]/75 p-4 backdrop-blur-sm">
      <div className="relative w-full max-w-md rounded-2xl border border-[#E4E6F1] bg-white p-6 shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20] sm:p-8">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close modal"
          className="absolute right-4 top-4 rounded-lg p-1.5 text-[#52506B] transition hover:bg-[#EEF0F8] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5">
          <InvexiaLogo />
          <div className="mt-4 flex rounded-xl bg-[#EEF0F8] p-1 dark:bg-[#17142C]">
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
                if (step === "credentials" && !phone) setStep("phone");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-bold transition ${
                mode === "register"
                  ? "bg-white text-[#0F766E] shadow-sm dark:bg-[#231F3D] dark:text-[#2DD4BF]"
                  : "text-[#52506B] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:text-white"
              }`}
            >
              Open Demat Account
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
                setStep("credentials");
              }}
              className={`flex-1 rounded-lg py-2 text-xs font-bold transition ${
                mode === "login"
                  ? "bg-white text-[#0F766E] shadow-sm dark:bg-[#231F3D] dark:text-[#2DD4BF]"
                  : "text-[#52506B] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:text-white"
              }`}
            >
              Login
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
            {error}
          </div>
        )}

        {step === "phone" && (
          <form onSubmit={handleSendOtp} className="space-y-4">
            <div>
              <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                Verify your mobile number
              </h3>
              <p className="mt-1 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                Enjoy ₹0 account opening and flat ₹0 brokerage for the first 30 days.
              </p>
            </div>
            <div className="flex overflow-hidden rounded-xl border border-[#D8DAE8] bg-white focus-within:border-[#0D9488] dark:border-[#2A2548] dark:bg-[#080712] dark:focus-within:border-[#2DD4BF]">
              <span className="flex items-center border-r border-[#D8DAE8] bg-[#F6F7FB] px-3 text-sm font-bold text-[#141126] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#F4F3FA]">
                +91
              </span>
              <input
                type="tel"
                maxLength={10}
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
                placeholder="Enter 10-digit mobile number"
                className="w-full bg-transparent px-3.5 py-2.5 text-sm text-[#141126] focus:outline-none dark:text-[#F4F3FA]"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-3 text-sm font-bold text-white transition hover:brightness-110"
            >
              Send OTP
            </button>
            <button
              type="button"
              onClick={() => setStep("credentials")}
              className="w-full text-center text-xs font-bold text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
            >
              Continue directly with Email &amp; Password
            </button>
          </form>
        )}

        {step === "otp" && (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div>
              <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                Enter 6-Digit OTP
              </h3>
              <p className="mt-1 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                Sent to <strong className="text-[#141126] dark:text-white">+91 {phone}</strong>
              </p>
            </div>

            <div className="rounded-xl border border-teal-300 bg-teal-50 px-3 py-2 text-xs text-teal-900 dark:border-[#2DD4BF]/35 dark:bg-[#0D9488]/15 dark:text-[#99F6E4]">
              Simulated OTP Demo: Enter <strong>123456</strong> to verify mobile number.
            </div>

            <div className="flex justify-between gap-2">
              {otpDigits.map((d, i) => (
                <input
                  key={i}
                  id={`otp-digit-${i}`}
                  type="text"
                  inputMode="numeric"
                  maxLength={1}
                  value={d}
                  onChange={(e) => handleOtpChange(i, e.target.value)}
                  className="h-11 w-11 rounded-xl border border-[#D8DAE8] bg-white text-center font-mono text-base font-bold text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white dark:focus:border-[#2DD4BF]"
                />
              ))}
            </div>

            <div className="flex items-center justify-between text-xs text-[#52506B] dark:text-[#A5A1C2]">
              <span>
                {otpTimer > 0 ? `Resend OTP in ${otpTimer}s` : "Didn't receive OTP?"}
              </span>
              <button
                type="button"
                disabled={otpTimer > 0}
                onClick={() => setOtpTimer(30)}
                className="font-bold text-[#0F766E] disabled:opacity-40 dark:text-[#2DD4BF]"
              >
                Resend
              </button>
            </div>

            <button
              type="submit"
              className="w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-3 text-sm font-bold text-white transition hover:brightness-110"
            >
              Verify &amp; Continue
            </button>
          </form>
        )}

        {step === "credentials" && (
          <form onSubmit={handleSubmitCredentials} className="space-y-3.5">
            <div>
              <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                {mode === "login"
                  ? "Sign in to Invexia Terminal"
                  : "Complete Your Free Demat & Paper Account"}
              </h3>
              {phone && mode === "register" && (
                <p className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Mobile +91 {phone} verified
                </p>
              )}
            </div>

            {mode === "register" && (
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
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
                    className="w-full rounded-xl border border-[#D8DAE8] bg-white py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-[#F4F3FA] dark:focus:border-[#2DD4BF]"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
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
                  className="w-full rounded-xl border border-[#D8DAE8] bg-white py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-[#F4F3FA] dark:focus:border-[#2DD4BF]"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89]" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full rounded-xl border border-[#D8DAE8] bg-white py-2.5 pl-9 pr-3 text-sm text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-[#F4F3FA] dark:focus:border-[#2DD4BF]"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-3 text-sm font-bold text-white transition hover:brightness-110 disabled:opacity-50"
            >
              {submitting
                ? "Connecting..."
                : mode === "login"
                ? "Sign In & Launch Terminal"
                : "Create Free Account (₹1,00,000 Paper Capital)"}
            </button>

            <div className="flex items-center justify-between pt-1 text-xs text-[#52506B] dark:text-[#A5A1C2]">
              <span className="inline-flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                Secured by Argon2id + MySQL 8
              </span>
              {mode === "register" && (
                <button
                  type="button"
                  onClick={() => setStep("phone")}
                  className="inline-flex items-center gap-1 font-bold text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
                >
                  <Phone className="h-3 w-3" />
                  Use Mobile OTP
                </button>
              )}
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
