"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { uploadVideo, processVideo } from "@/lib/api";

const ACCEPTED = [".mp4", ".mov"];
const MAX_SIZE_GB = 4;

export default function UploadPage() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) validate(f);
  }

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (f) validate(f);
  }

  function validate(f: File) {
    const ext = f.name.slice(f.name.lastIndexOf(".")).toLowerCase();
    if (!ACCEPTED.includes(ext)) {
      setError(`Unsupported format "${ext}". Accepted: ${ACCEPTED.join(", ")}`);
      return;
    }
    if (f.size > MAX_SIZE_GB * 1024 ** 3) {
      setError(`File is larger than ${MAX_SIZE_GB} GB.`);
      return;
    }
    setError(null);
    setFile(f);
  }

  async function handleUpload() {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const { id } = await uploadVideo(file);
      await processVideo(id);
      router.push(`/videos/${id}`);
    } catch (err: any) {
      setError(err.message ?? "Upload failed.");
      setUploading(false);
    }
  }

  return (
    <div className="max-w-xl mx-auto mt-16">
      <h1 className="text-2xl font-bold mb-2">Upload a Video</h1>
      <p className="text-gray-400 text-sm mb-8">
        MP4 or MOV, up to 4 GB. Processing takes a few minutes depending on video length.
      </p>

      {/* Drop zone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        onClick={() => inputRef.current?.click()}
        className="border-2 border-dashed border-gray-700 rounded-xl p-12 text-center cursor-pointer
                   hover:border-brand-500 transition-colors"
      >
        {file ? (
          <div>
            <p className="font-medium">{file.name}</p>
            <p className="text-gray-400 text-sm mt-1">
              {(file.size / 1024 ** 2).toFixed(1)} MB
            </p>
          </div>
        ) : (
          <p className="text-gray-400">
            Drag and drop an MP4 or MOV here, or click to browse.
          </p>
        )}
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED.join(",")}
          className="hidden"
          onChange={handleChange}
        />
      </div>

      {error && (
        <p className="text-red-400 text-sm mt-3">{error}</p>
      )}

      <button
        disabled={!file || uploading}
        onClick={handleUpload}
        className="mt-6 w-full bg-brand-600 hover:bg-brand-700 disabled:opacity-40
                   disabled:cursor-not-allowed text-white font-semibold py-3 rounded-lg
                   transition-colors"
      >
        {uploading ? "Uploading & starting pipeline…" : "Upload and Process"}
      </button>
    </div>
  );
}
