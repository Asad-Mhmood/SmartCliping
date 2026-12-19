"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { getRender, downloadUrl } from "@/lib/api";

export default function ClipDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [render, setRender] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: NodeJS.Timeout;
    async function poll() {
      try {
        const r = await getRender(id);
        setRender(r);
        if (r.status === "done" || r.status === "error") {
          clearInterval(timer);
        }
      } catch (e: any) {
        setError(e.message);
        clearInterval(timer);
      }
    }
    poll();
    timer = setInterval(poll, 3000);
    return () => clearInterval(timer);
  }, [id]);

  if (error) return (
    <div className="mt-16 text-center text-red-400">{error}</div>
  );

  if (!render) return (
    <p className="mt-16 text-center text-gray-400">Loading…</p>
  );

  return (
    <div className="max-w-lg mx-auto space-y-6 mt-12">
      <h1 className="text-xl font-bold">Rendered Clip</h1>

      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5 space-y-3 text-sm">
        <div className="flex justify-between">
          <span className="text-gray-400">Render ID</span>
          <span className="font-mono text-xs">{render.id}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">Status</span>
          <span className={render.status === "done" ? "text-green-400" : render.status === "error" ? "text-red-400" : "text-yellow-400"}>
            {render.status}
          </span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">Caption style</span>
          <span>{render.caption_style}</span>
        </div>
      </div>

      {render.status === "rendering" && (
        <div className="text-center text-sm text-gray-400 animate-pulse">
          Rendering in progress…
        </div>
      )}

      {render.status === "done" && (
        <a
          href={downloadUrl(id)}
          download
          className="block w-full text-center bg-brand-600 hover:bg-brand-700 text-white
                     font-semibold py-3 rounded-lg transition-colors"
        >
          Download MP4
        </a>
      )}

      {render.status === "error" && (
        <p className="text-red-400 text-sm">
          Render failed. Check the API logs for details.
        </p>
      )}
    </div>
  );
}
