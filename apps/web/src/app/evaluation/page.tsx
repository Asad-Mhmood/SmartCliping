"use client";

import { useEffect, useState } from "react";
import { getEvaluations, submitEvaluation } from "@/lib/api";

type Label = "standalone" | "context_dependent" | "weak";

interface EvalRecord {
  id: string;
  candidate_id: string;
  human_label: Label;
  notes: string | null;
  reviewer: string | null;
  created_at: string;
}

const LABEL_COLORS: Record<Label, string> = {
  standalone:        "bg-green-800 text-green-200",
  context_dependent: "bg-red-800 text-red-200",
  weak:              "bg-yellow-800 text-yellow-200",
};

export default function EvaluationPage() {
  const [evals, setEvals] = useState<EvalRecord[]>([]);
  const [candidateId, setCandidateId] = useState("");
  const [label, setLabel] = useState<Label>("standalone");
  const [notes, setNotes] = useState("");
  const [reviewer, setReviewer] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const data = await getEvaluations();
    setEvals(data);
  }

  useEffect(() => { load(); }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!candidateId.trim()) return;
    try {
      await submitEvaluation({
        candidate_id: candidateId.trim(),
        human_label: label,
        notes: notes || undefined,
        reviewer: reviewer || undefined,
      });
      setMsg("Evaluation submitted.");
      setCandidateId("");
      setNotes("");
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
    setTimeout(() => setMsg(null), 3000);
  }

  // Aggregate stats
  const total = evals.length;
  const counts: Record<Label, number> = { standalone: 0, context_dependent: 0, weak: 0 };
  for (const e of evals) {
    if (e.human_label in counts) counts[e.human_label as Label]++;
  }
  const standaloneRate = total > 0 ? ((counts.standalone / total) * 100).toFixed(0) : "—";

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-2xl font-bold">Evaluation</h1>
        <p className="text-gray-400 text-sm mt-1">
          Label candidate clips to build the gold set and measure standalone approval rate.
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-4">
        {(["standalone", "context_dependent", "weak"] as Label[]).map((l) => (
          <div key={l} className="bg-gray-900 border border-gray-800 rounded-xl p-4">
            <div className="text-2xl font-bold">{counts[l]}</div>
            <div className={`text-xs mt-1 inline-block px-2 py-0.5 rounded ${LABEL_COLORS[l]}`}>
              {l.replace("_", " ")}
            </div>
          </div>
        ))}
      </div>

      <div className="text-sm text-gray-400">
        Standalone approval rate: <span className="text-white font-semibold">{standaloneRate}%</span>
        &nbsp;({total} total labels)
      </div>

      {/* Submit form */}
      <form onSubmit={handleSubmit} className="bg-gray-900 border border-gray-800 rounded-xl p-6 space-y-4">
        <h2 className="font-semibold">Submit a Label</h2>
        <div>
          <label className="text-xs text-gray-400 block mb-1">Candidate ID</label>
          <input
            value={candidateId}
            onChange={(e) => setCandidateId(e.target.value)}
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm
                       focus:outline-none focus:border-brand-500"
            placeholder="Paste candidate ID from the review screen"
          />
        </div>
        <div>
          <label className="text-xs text-gray-400 block mb-1">Label</label>
          <select
            value={label}
            onChange={(e) => setLabel(e.target.value as Label)}
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm
                       focus:outline-none focus:border-brand-500"
          >
            <option value="standalone">standalone</option>
            <option value="context_dependent">context_dependent</option>
            <option value="weak">weak</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-400 block mb-1">Notes (optional)</label>
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm
                       focus:outline-none focus:border-brand-500"
          />
        </div>
        <div>
          <label className="text-xs text-gray-400 block mb-1">Reviewer (optional)</label>
          <input
            value={reviewer}
            onChange={(e) => setReviewer(e.target.value)}
            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm
                       focus:outline-none focus:border-brand-500"
          />
        </div>
        <button
          type="submit"
          className="bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold
                     px-4 py-2 rounded-lg transition-colors"
        >
          Submit
        </button>
        {msg && <p className="text-sm text-gray-300">{msg}</p>}
      </form>

      {/* Table */}
      {evals.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="border-b border-gray-800 text-gray-400 text-xs">
                <th className="text-left py-2 pr-4">Candidate ID</th>
                <th className="text-left py-2 pr-4">Label</th>
                <th className="text-left py-2 pr-4">Reviewer</th>
                <th className="text-left py-2">Notes</th>
              </tr>
            </thead>
            <tbody>
              {evals.map((e) => (
                <tr key={e.id} className="border-b border-gray-900">
                  <td className="py-2 pr-4 font-mono text-xs text-gray-400">{e.candidate_id.slice(0, 8)}…</td>
                  <td className="py-2 pr-4">
                    <span className={`inline-block px-2 py-0.5 rounded text-xs ${LABEL_COLORS[e.human_label]}`}>
                      {e.human_label.replace("_", " ")}
                    </span>
                  </td>
                  <td className="py-2 pr-4 text-gray-400">{e.reviewer ?? "—"}</td>
                  <td className="py-2 text-gray-400">{e.notes ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
