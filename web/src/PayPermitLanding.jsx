import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Ban,
  Check,
  Info,
  LockKeyhole,
  Menu,
  RotateCcw,
  Scale,
  ShieldCheck,
  X,
} from "lucide-react";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/inter/800.css";
import "./landing.css";

const steps = [
  {
    icon: Scale,
    title: "You set the rule",
    text: "You tell your agent what it may spend. The extractor reads only your message, not page or agent text, and produces a narrow mandate: budget, per-payment cap, categories, and merchants.",
  },
  {
    icon: ShieldCheck,
    title: "It proves the mandate",
    text: "Z3 checks the mandate against your guardrails and today's spend. If the mandate can't exceed those rules, it proves it; if it can, it returns a counterexample payment.",
  },
  {
    icon: RotateCcw,
    title: "It repairs or blocks",
    text: "A repair narrows scope or relaxes money limits only; it is re-proven before any retry. If no safe repair exists, the payment is blocked and the reason is shown.",
  },
];

const proofRows = [
  ["Attempted", "$25.00 · gift_cards · merchant_x"],
  ["Mandate", "Allows gift_cards; budget and merchants set"],
  ["Guardrail", "gift_cards blocked"],
  ["Z3 result", "Counterexample: satisfies the mandate, violates the guardrail"],
  ["Repair", "Drop gift_cards from the mandate (scope narrowing)"],
  ["After repair", "Re-proven clean; the attempt is still blocked"],
];

const does = [
  "Extract a mandate from the spender's own message",
  "Prove it against guardrails and today's spend with Z3",
  "Show a counterexample and a re-proven repair",
  "Record activity and support replay",
];

const doesnt = [
  "Make real payments or touch PayPal keys",
  "Add login or multi-user accounts",
  "Let the UI decide allow/block or edit the mandate",
  "Judge whether the price, item, or purchase is a good idea",
];

function HeroVisual() {
  return (
    <div className="relative mx-auto w-full max-w-[560px]">
      <div className="absolute inset-x-12 bottom-4 h-16 rounded-full bg-[#141210]/10 blur-2xl" />

      <div className="relative rounded-[24px] border border-line bg-white p-4 landing-shadow-soft">
              <div className="absolute inset-x-4 top-0 h-1 rounded-full bg-coral" />

              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="grid h-9 w-9 place-items-center rounded-full bg-coral text-ink">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-muted">
                PayPermit
              </p>
              <p className="text-sm font-semibold leading-5 text-ink">Local firewall</p>
            </div>
          </div>
          <span className="rounded-full bg-[#E8F8EF] px-2 py-1 text-[9px] font-semibold text-[#176B45]">
            Connected
          </span>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl bg-soft p-3">
            <p className="text-[9px] font-bold uppercase tracking-wider text-muted">
              Your rules
            </p>
            <p className="mt-2 text-sm font-semibold text-ink">
              $250 · electronics · merchant_a
            </p>
            <p className="mt-1 text-[10px] leading-5 text-slate">
              One mandate, six categories, USD.
            </p>
          </div>
          <div className="rounded-xl bg-soft p-3">
            <p className="text-[9px] font-bold uppercase tracking-wider text-muted">
              Agent request
            </p>
            <p className="mt-2 text-sm font-semibold text-ink">
              $180.00 · electronics · merchant_a
            </p>
            <p className="mt-1 text-[10px] leading-5 text-[#176B45]">
              Within the mandate
            </p>
          </div>
        </div>

        <div className="mt-3 rounded-xl bg-ink p-3 text-white">
          <div className="flex items-center justify-between gap-3">
            <p className="text-[9px] font-bold uppercase tracking-[0.16em] text-white/50">
              Z3 proof
            </p>
            <span className="rounded-full bg-[#3ECF8E] px-2 py-1 text-[9px] font-bold text-ink">
              CLEARED
            </span>
          </div>
          <p className="mt-2 text-[11px] leading-5 text-white/75">
            The mandate can never exceed your guardrails.
          </p>
        </div>

        <div className="mt-3 flex items-start gap-2 rounded-xl border border-dashed border-line p-3 text-[10px] leading-5 text-slate">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted" />
          The UI shows the proof; it never decides allow/block or edits the mandate.
        </div>
      </div>

      <div className="absolute -right-3 -top-3 rounded-full bg-coral px-3 py-2 text-[10px] font-semibold text-ink landing-shadow-card">
        Local demo
      </div>
    </div>
  );
}

export default function PayPermitLanding() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    document.title = "PayPermit — Local payment firewall demo";
  }, []);

  return (
    <div className="paypermit-landing bg-white text-ink">
      <header className="sticky top-0 z-50 border-b border-line bg-white/95 backdrop-blur">
        <div className="landing-container flex h-[72px] items-center justify-between gap-4">
          <Link
            to="/"
            onClick={() => setOpen(false)}
            aria-label="PayPermit home"
            className="flex items-center gap-2.5"
          >
            <span className="grid h-9 w-9 place-items-center rounded-[10px] bg-coral text-ink">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <span className="leading-tight">
              <span className="block text-base font-semibold tracking-[-0.035em] text-ink">
                PayPermit
              </span>
              <span className="block text-[9px] uppercase tracking-[0.16em] text-muted">
                payment firewall / local demo
              </span>
            </span>
          </Link>

          <nav className="hidden items-center gap-6 lg:flex" aria-label="Primary">
            <a href="#how" className="text-sm font-medium text-slate transition hover:text-ink">
              How it works
            </a>
            <a href="#proof" className="text-sm font-medium text-slate transition hover:text-ink">
              Proof &amp; repair
            </a>
            <a href="#limits" className="text-sm font-medium text-slate transition hover:text-ink">
              Scope &amp; limits
            </a>
          </nav>

          <div className="hidden items-center gap-3 lg:flex">
            <Link
              to="/app"
              className="inline-flex items-center gap-2 rounded-full bg-ink px-4 py-2.5 text-sm font-semibold text-[#FF5A26] transition hover:bg-black"
            >
              Open demo
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <button
            type="button"
            className="grid h-10 w-10 place-items-center rounded-full border border-line text-ink lg:hidden"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label="Toggle menu"
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {open ? (
          <div id="mobile-nav" className="border-t border-line bg-white lg:hidden">
            <div className="landing-container py-4">
              <nav className="flex flex-col items-start gap-1" aria-label="Mobile">
                <a
                  href="#how"
                  onClick={() => setOpen(false)}
                  className="w-full rounded-lg px-2 py-2.5 text-sm font-medium text-slate transition hover:bg-soft hover:text-ink"
                >
                  How it works
                </a>
                <a
                  href="#proof"
                  onClick={() => setOpen(false)}
                  className="w-full rounded-lg px-2 py-2.5 text-sm font-medium text-slate transition hover:bg-soft hover:text-ink"
                >
                  Proof &amp; repair
                </a>
                <a
                  href="#limits"
                  onClick={() => setOpen(false)}
                  className="w-full rounded-lg px-2 py-2.5 text-sm font-medium text-slate transition hover:bg-soft hover:text-ink"
                >
                  Scope &amp; limits
                </a>
              </nav>
              <Link
                to="/app"
                onClick={() => setOpen(false)}
                className="mt-4 inline-flex w-full items-center justify-center rounded-full bg-ink px-5 py-3 text-sm font-semibold text-[#FF5A26]"
              >
                Open demo
                <ArrowRight className="ml-2 h-4 w-4" />
              </Link>
            </div>
          </div>
        ) : null}
      </header>

      <main>
        <section className="relative overflow-hidden bg-white">
          <div className="pointer-events-none absolute inset-0 landing-grid [mask-image:radial-gradient(ellipse_at_50%_0%,#000_6%,transparent_70%)]" />
          <div className="landing-container relative grid gap-12 py-14 lg:grid-cols-[1.03fr_0.97fr] lg:items-center lg:py-24">
            <div>
              <div className="mb-4 h-1 w-20 rounded-full bg-coral" />
              <div className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-3 py-1.5 landing-shadow-card">
                <span className="h-2 w-2 rounded-full bg-[#3ECF8E]" />
                <span className="text-xs font-medium text-slate">
                  Local demo · simulated payments
                </span>
              </div>

              <h1 className="mt-6 max-w-[720px] text-[2.5rem] font-semibold leading-[1.02] tracking-[-0.055em] text-ink sm:text-6xl lg:text-[3.9rem]">
                A firewall between your AI agent and PayPal.
              </h1>

              <p className="mt-6 max-w-[590px] text-lg leading-8 text-slate">
                Tell your agent what you're allowed to spend. PayPermit extracts
                a narrow mandate from your message, proves it against your rules
                with Z3, and only lets a payment through when it stays inside
                those rules. If it doesn't, it shows why and a repair that gets
                re-proven.
              </p>

              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  to="/app"
                  className="inline-flex items-center gap-2 rounded-full bg-coral px-6 py-3.5 text-sm font-semibold text-ink transition hover:bg-amber"
                >
                  Open the demo
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <a
                  href="#how"
                  className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-6 py-3.5 text-sm font-semibold text-ink transition hover:border-ink"
                >
                  How it works
                  <ArrowUpRight className="h-4 w-4" />
                </a>
              </div>

              <p className="mt-5 flex items-start gap-2 text-[11px] leading-5 text-muted">
                <LockKeyhole className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                Simulated payments only. No real money or PayPal keys. The UI
                never decides allow/block or edits the mandate.
              </p>
            </div>

            <HeroVisual />
          </div>
        </section>

        <section id="how" className="bg-soft py-16 sm:py-20">
          <div className="landing-container">
            <div className="max-w-[820px]">
              <p className="landing-eyebrow">
                <Scale className="h-3.5 w-3.5" />
                What it is / How it works
              </p>
              <h2 className="landing-title mt-4">
                Your rules are the authority; the proof is the reason.
              </h2>
              <div className="mt-5 h-1 w-20 rounded-full bg-coral" />
              <p className="landing-body mt-4">
                PayPermit is a local demo of a checkable payment firewall. An
                LLM extracts a narrow mandate from the spender's own message, and
                Z3 proves the mandate can never exceed your guardrails and
                today's spend. If the mandate fits, the payment is checked
                against it. If it doesn't, the system shows the exact payment
                that would slip through and offers only fixes it re-verifies
                with Z3.
              </p>
            </div>

            <div className="mt-10 grid gap-4 md:grid-cols-3">
              {steps.map((step, index) => {
                const Icon = step.icon;
                return (
                  <div
                    key={step.title}
                    className="rounded-2xl border border-line bg-white p-5 landing-shadow-card"
                  >
                    <div className="flex items-center justify-between">
                      <span className="grid h-10 w-10 place-items-center rounded-xl bg-coral text-ink">
                        <Icon className="h-5 w-5" />
                      </span>
                      <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#C7431F]">
                        0{index + 1}
                      </span>
                    </div>
                    <h3 className="mt-5 text-lg font-semibold tracking-[-0.03em] text-ink">
                      {step.title}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-slate">{step.text}</p>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 flex items-start gap-3 rounded-2xl border border-l-4 border-l-coral border-line bg-white p-4">
              <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-coral" />
              <p className="text-xs leading-6 text-slate">
                <span className="font-semibold text-ink">
                  The UI is a viewer/controller.
                </span>{" "}
                It never decides allow/block or edits the mandate; the API and
                CLI/eval stay the source of truth.
              </p>
            </div>
          </div>
        </section>

        <section id="proof" className="relative overflow-hidden bg-charcoal py-16 sm:py-20">
          <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-coral/20 blur-3xl" />
          <div className="landing-container relative">
            <div className="grid gap-10 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
              <div>
                <p className="landing-eyebrow landing-eyebrow-light">
                  <Ban className="h-3.5 w-3.5" />
                  Proof, not just a block
                </p>
                <h2 className="mt-4 text-balance text-[2rem] font-semibold leading-[1.05] tracking-[-0.045em] text-white sm:text-[3rem]">
                  When something doesn't fit, the UI shows why.
                </h2>
                <p className="mt-4 text-sm leading-7 text-white/70">
                  A blocked payment is not a black box. The demo shows the
                  mandate, the guardrail that failed, a Z3 counterexample, and a
                  repair that is re-proven before retry.
                </p>
                <div className="mt-6 flex flex-wrap gap-2">
                  <span className="rounded-full border border-white/15 px-3 py-1.5 text-[10px] font-semibold text-white/75">
                    Counterexample
                  </span>
                  <span className="rounded-full border border-coral/60 bg-coral/10 px-3 py-1.5 text-[10px] font-semibold text-[#FFB08A]">
                    Re-proven repair
                  </span>
                  <span className="rounded-full border border-white/15 px-3 py-1.5 text-[10px] font-semibold text-white/75">
                    Activity / replay
                  </span>
                </div>
              </div>

              <div className="relative overflow-hidden rounded-[24px] border border-white/10 bg-white/[0.04] p-4 sm:p-5">
                <div className="absolute inset-x-4 top-0 h-1 rounded-full bg-coral" />
                <div className="absolute bottom-0 left-0 top-0 w-1 bg-coral" />

                <div className="flex items-center justify-between gap-3">
                  <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#FFB08A]">
                    Blocked attempt
                  </p>
                  <span className="rounded-full bg-[#FDE7E1] px-2 py-1 text-[9px] font-bold text-[#B23A22]">
                    Blocked
                  </span>
                </div>

                <div className="mt-4 space-y-2">
                  {proofRows.map(([label, value]) => (
                    <div
                      key={label}
                      className="grid grid-cols-[104px_1fr] gap-3 rounded-xl bg-white/[0.04] px-3 py-2.5"
                    >
                      <p className="text-[9px] font-bold uppercase tracking-wider text-white/40">
                        {label}
                      </p>
                      <p className="text-[11px] leading-5 text-white/85">{value}</p>
                    </div>
                  ))}
                </div>

                <div className="mt-4 rounded-xl bg-[#E8F8EF] p-3 text-[11px] leading-5 text-[#176B45]">
                  After a scope-narrowing repair: the attempt is still blocked,
                  and a $49.99 electronics purchase settles while the $25.00
                  gift-card payment stays blocked.
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="limits" className="bg-white py-16 sm:py-20">
          <div className="landing-container">
            <div className="grid gap-10 lg:grid-cols-[1fr_1fr] lg:items-start">
              <div>
                <p className="landing-eyebrow">
                  <Info className="h-3.5 w-3.5" />
                  Scope &amp; limits
                </p>
                <h2 className="landing-title mt-4">
                  What this demo does and doesn't do.
                </h2>
                <div className="mt-5 h-1 w-20 rounded-full bg-coral" />

                <div className="mt-6 grid gap-4 sm:grid-cols-2">
                  <div className="rounded-2xl border border-line bg-soft p-5">
                    <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#176B45]">
                      Does
                    </p>
                    <ul className="mt-3 space-y-2.5">
                      {does.map((item) => (
                        <li key={item} className="flex items-start gap-2 text-xs leading-5 text-slate">
                          <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#176B45]" />
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-2xl border border-line bg-white p-5">
                    <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#B23A22]">
                      Doesn't
                    </p>
                    <ul className="mt-3 space-y-2.5">
                      {doesnt.map((item) => (
                        <li key={item} className="flex items-start gap-2 text-xs leading-5 text-slate">
                          <Ban className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#B23A22]" />
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  {["USD", "One spender", "Six categories", "Local state", "Simulated"].map(
                    (item) => (
                      <span
                        key={item}
                        className="rounded-full border border-coral/30 bg-white px-3 py-1.5 text-[10px] font-semibold text-[#8A3A22]"
                      >
                        {item}
                      </span>
                    ),
                  )}
                </div>

                <p className="mt-4 text-[11px] leading-5 text-muted">
                  It doesn't know whether the item is what you wanted, whether
                  the price is fair, or whether the purchase is a good idea.
                </p>
              </div>

              <div className="rounded-[24px] bg-coral p-6 text-ink sm:p-8">
                <p className="text-[10px] font-bold uppercase tracking-[0.2em]">
                  Open the demo
                </p>
                <h3 className="mt-3 text-2xl font-semibold leading-tight tracking-[-0.04em]">
                  Run the local firewall on a real scenario.
                </h3>
                <p className="mt-3 text-sm leading-6 text-ink/80">
                  The UI calls the same JSON API; the CLI/eval stay the source
                  of truth. Simulated payments only.
                </p>
                <Link
                  to="/app"
                  className="mt-5 inline-flex items-center gap-2 rounded-full bg-ink px-5 py-3 text-sm font-semibold text-[#FF5A26] transition hover:bg-black"
                >
                  Open the demo
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <div className="mt-5 rounded-xl bg-white/70 p-3 font-mono text-[10px] leading-5 text-ink">
                  <p>.\.venv\Scripts\python.exe -m paypermit.demo</p>
                  <p>.\.venv\Scripts\python.exe -m paypermit.cli eval</p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="relative bg-white py-8">
        <div className="absolute inset-x-0 top-0 h-1 bg-coral" />
        <div className="landing-container flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-[9px] bg-coral text-ink">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <p className="text-xs text-slate">
              PayPermit — local payment firewall demo.
            </p>
          </div>
          <p className="text-[11px] leading-5 text-muted">
            Simulated payments only. No real money or PayPal keys. The UI never
            decides allow/block; the CLI/eval are the source of truth.
          </p>
          <Link
            to="/app"
            className="inline-flex items-center gap-1 text-xs font-semibold text-ink transition hover:text-coral"
          >
            Open demo
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </footer>
    </div>
  );
}
