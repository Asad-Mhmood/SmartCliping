"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  getVideo,
  getCandidates,
  approveCandidate,
  renderCandidate,
  VideoStatus,
  Candidate,
} from "@/lib/api";

const STAGE_ORDER = ["uploaded", "extracting", "transcribing", "segmenting", "scoring", "done", "error"];

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    done:        "bg-green-800 text-green-200",
    error:       "bg-red-800 text-red-200",
    scoring:     "bg-yellow-800 text-yellow-200",
    transcribing:"bg-blue-800 text-blue-200",
    extracting:  "bg-blue-900 text-blue-300",
    segmenting:  "bg-purple-800 text-purple-200",
    uploaded:    "bg-gray-700 text-gray-300",
  };
  return (
    <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${colors[status] ?? "bg-gray-700 text-gray-300"}`}>
      {status}
    </span>
  );
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-20 text-gray-400 shrink-0">{label}</span>
      <div className="flex-1 bg-gray-800 rounded-full h-1.5">
        <div
          className="bg-brand-500 h-1.5 rounded-full"
          style={{ width: `${(value / 10) * 100}%` }}
        />
      </div>
      <span className="w-6 text-right text-gray-300">{value.toFixed(1)}</span>
    </div>
  );
}

function VerdictBadge({ verdict }: { verdict: string | null }) {
  if (!verdict) return null;
  const styles: Record<string, string> = {
    accept: "bg-green-800 text-green-200",
    revise: "bg-yellow-800 text-yellow-200",
    reject: "bg-red-800 text-red-200",
  };
  return (
    <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${styles[verdict] ?? "bg-gray-700"}`}>
      critic: {verdict}
    </span>
  );
}

function CandidateCard({ candidate, onApprove, onReject, onRender }: {
  candidate: Candidate;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  onRender: (id: string) => void;
}) {
  const s = candidate.score;
  const dur = candidate.duration.toFixed(0);

  return (
    <div className="border border-gray-800 rounded-xl p-5 space-y-3">
      <div className="flex items-start justify-between gap-4">
        <div>
          <span className="text-sm text-gray-400">
            {candidate.start_sec.toFixed(1)}s – {candidate.end_sec.toFixed(1)}s
            &nbsp;·&nbsp;{dur}s
          </span>
          {s && (
            <span className="ml-3 text-sm font-semibold text-brand-500">
              score {s.final_score.toFixed(2)}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {s && <VerdictBadge verdict={s.critic_verdict} />}
          <StatusBadge status={candidate.status} />
        </div>
      </div>

      {/* Transcript excerpt */}
      <p className="text-sm text-gray-300 line-clamp-4 leading-relaxed">{candidate.text}</p>

      {/* Scores */}
      {s && (
        <div className="space-y-1 pt-1">
          <ScoreBar label="Standalone" value={s.standalone} />
          <ScoreBar label="Hook"       value={s.hook} />
          <ScoreBar label="Payoff"     value={s.payoff} />
          <ScoreBar label="Context"    value={s.context} />
          <ScoreBar label="Value"      value={s.value} />
        </div>
      )}

      {/* Agent reason */}
      {s?.reason && (
        <p className="text-xs text-gray-500 italic">{s.reason}</p>
      )}

      {/* Critic reason */}
      {s?.critic_reason && (
        <p className="text-xs text-orange-400">Critic: {s.critic_reason}</p>
      )}

      {/* Missing context warnings */}
      {s && s.missing_context.length > 0 && (
        <div className="text-xs text-red-400">
          Missing context: {s.missing_context.join(", ")}
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-2 pt-1">
        {candidate.status === "pending" && (
          <>
            <button
              onClick={() => onApprove(candidate.id)}
              className="px-3 py-1.5 bg-green-700 hover:bg-green-600 text-white text-xs rounded-lg transition-colors"
            >
              Approve
            </button>
            <button
              onClick={() => onReject(candidate.id)}
              className="px-3 py-1.5 bg-red-800 hover:bg-red-700 text-white text-xs rounded-lg transition-colors"
            >
              Reject
            </button>
          </>
        )}
        {candidate.status === "approved" && (
          <button
            onClick={() => onRender(candidate.id)}
            className="px-3 py-1.5 bg-brand-600 hover:bg-brand-700 text-white text-xs rounded-lg transition-colors"
          >
            Render Clip
          </button>
        )}
        {candidate.status === "rejected" && (
          <span className="text-xs text-gray-500 py-1.5">Rejected</span>
        )}
      </div>
    </div>
  );
}

export default function VideoPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [video, setVideo] = useState<VideoStatus | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const refresh = useCallback(async () => {
    const v = await getVideo(id);
    setVideo(v);
    if (v.status === "done") {
      const cl = await getCandidates(id);
      setCandidates(cl.candidates);
    }
  }, [id]);

  useEffect(() => {
    refresh();
    const timer = setInterval(async () => {
      const v = await getVideo(id);
      setVideo(v);
      if (v.status === "done" || v.status === "error") {
        clearInterval(timer);
        if (v.status === "done") {
          const cl = await getCandidates(id);
          setCandidates(cl.candidates);
        }
      }
    }, 4000);
    return () => clearInterval(timer);
  }, [id, refresh]);

  async function handleApprove(candidateId: string) {
    await approveCandidate(candidateId, true);
    showToast("Approved.");
    refresh();
  }

  async function handleReject(candidateId: string) {
    await approveCandidate(candidateId, false);
    showToast("Rejected.");
    refresh();
  }

  async function handleRender(candidateId: string) {
    const job = await renderCandidate(candidateId);
    showToast(`Render queued — job ${job.job_id}`);
    router.push(`/clips/${job.job_id}`);
  }

  if (!video) return <p className="text-gray-400 mt-16 text-center">Loading…</p>;

  const isProcessing = !["done", "error"].includes(video.status);
  const stageIdx = STAGE_ORDER.indexOf(video.status);

  return (
    <div className="space-y-8">
      {toast && (
        <div className="fixed top-4 right-4 bg-gray-800 border border-gray-600 rounded-lg px-4 py-2 text-sm shadow-lg z-50">
          {toast}
        </div>
      )}

      {/* Header */}
      <div>
        <h1 className="text-xl font-bold">{video.filename}</h1>
        <div className="flex items-center gap-3 mt-1 text-sm text-gray-400">
          {video.duration && <span>{Math.round(video.duration)}s</span>}
          {video.resolution && <span>{video.resolution}</span>}
          <StatusBadge status={video.status} />
        </div>
      </div>

      {/* Pipeline progress */}
      {isProcessing && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <p className="text-sm font-medium mb-4">Processing…</p>
          <div className="flex gap-1">
            {["extracting", "transcribing", "segmenting", "scoring"].map((stage, i) => (
              <div
                key={stage}
                className={`flex-1 h-2 rounded-full transition-colors ${
                  i < stageIdx - 1
                    ? "bg-brand-500"
                    : i === stageIdx - 1
                    ? "bg-brand-500 animate-pulse"
                    : "bg-gray-700"
                }`}
              />
            ))}
          </div>
          <p className="text-xs text-gray-400 mt-2 capitalize">{video.status}…</p>
        </div>
      )}

      {video.status === "error" && (
        <div className="bg-red-900/30 border border-red-700 rounded-xl p-5 text-sm text-red-300">
          Pipeline failed. Check the API logs for details.
        </div>
      )}

      {/* Candidates */}
      {video.status === "done" && (
        <div className="space-y-4">
          <h2 className="text-lg font-semibold">
            Candidates ({candidates.length})
          </h2>
          {candidates.length === 0 && (
            <p className="text-gray-400 text-sm">No candidates generated.</p>
          )}
          {candidates.map((c) => (
            <CandidateCard
              key={c.id}
              candidate={c}
              onApprove={handleApprove}
              onReject={handleReject}
              onRender={handleRender}
            />
          ))}
        </div>
      )}
    </div>
  );
}
