"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, Flag, X } from "lucide-react";
import { submitDataFeedback } from "@/lib/api";

interface ReportIssueModalProps {
  localitySlug?: string;
  localityName?: string;
  triggerClassName?: string;
  triggerLabel?: string;
}

export function ReportIssueModal({
  localitySlug,
  localityName,
  triggerClassName,
  triggerLabel = "Report an issue with this data",
}: ReportIssueModalProps) {
  const [open, setOpen] = useState(false);
  const [issueType, setIssueType] = useState("wrong_rent");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (note.trim().length < 5) {
      setError("Please add at least 5 characters describing what looks wrong.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await submitDataFeedback({
        page_url:
          typeof window !== "undefined" ? window.location.pathname : "/",
        locality_slug: localitySlug ?? null,
        issue_type: issueType,
        note: note.trim(),
      });
      setSubmitted(true);
      setNote("");
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Could not submit report right now."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setOpen(true);
          setSubmitted(false);
          setError(null);
        }}
        className={
          triggerClassName ||
          "inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 underline decoration-slate-300 underline-offset-2 hover:text-blue-600 dark:text-slate-400 dark:hover:text-blue-400"
        }
      >
        <Flag className="h-3.5 w-3.5" />
        <span>{triggerLabel}</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="report-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2
                  id="report-modal-title"
                  className="text-base font-bold text-slate-900 dark:text-slate-100"
                >
                  Report a Data Issue
                </h2>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {localityName
                    ? `Regarding ${localityName}. `
                    : ""}
                  No account or personal info required.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close report dialog"
                onClick={() => setOpen(false)}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {submitted ? (
              <div className="mt-4 space-y-3 rounded-xl border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-800 dark:bg-teal-950/60 dark:text-teal-200">
                <div className="flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="h-4 w-4 text-teal-600 dark:text-teal-400" />
                  <span>Thank you — your report has been logged.</span>
                </div>
                <p>
                  We review reported anomalies during our dataset and OpenStreetMap refresh cycle.
                </p>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white dark:bg-blue-600"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="mt-4 space-y-3">
                <div>
                  <label
                    htmlFor="feedback-issue-type"
                    className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    What looks wrong?
                  </label>
                  <select
                    id="feedback-issue-type"
                    value={issueType}
                    onChange={(e) => setIssueType(e.target.value)}
                    className="min-h-[42px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100"
                  >
                    <option value="wrong_rent">Rent range looks outdated or off</option>
                    <option value="wrong_location">Map pin or locality name mismatch</option>
                    <option value="missing_metro">Missing or wrong Namma Metro station</option>
                    <option value="outdated_amenity">Amenities count seems incorrect</option>
                    <option value="other">Other issue</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="feedback-note"
                    className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    Details (please do not enter personal info)
                  </label>
                  <textarea
                    id="feedback-note"
                    rows={3}
                    required
                    minLength={5}
                    maxLength={1000}
                    placeholder="e.g., 2 BHK rents in this area are currently around ₹38,000..."
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100"
                  />
                </div>

                {error && (
                  <p className="flex items-center gap-1.5 text-xs font-medium text-amber-700 dark:text-amber-300">
                    <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                    {error}
                  </p>
                )}

                <div className="flex justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setOpen(false)}
                    className="min-h-[40px] rounded-lg border border-slate-300 px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="min-h-[40px] rounded-lg bg-blue-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    {submitting ? "Submitting..." : "Submit Report"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}
