"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "../context/AuthContext";

// Wrap pages like /analyze, /results, /history:  <ProtectedRoute>...</ProtectedRoute>
export default function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="page-loading" role="status">
        <div className="spinner spinner-dark" />
        <span>Loading…</span>
      </div>
    );
  }
  return children;
}
