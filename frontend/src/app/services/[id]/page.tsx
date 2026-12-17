"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Brain, RefreshCw, Server } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Navbar } from "@/components/Navbar";
import { fetchMentalModels, fetchServices, refreshMentalModels } from "@/lib/api";
import type { MentalModelItem, ServiceInfo } from "@/lib/types";

export default function ServiceDetailPage() {
  const params = useParams();
  const serviceId = String(params.id || "payments-service");
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [models, setModels] = useState<MentalModelItem[]>([]);
  const [series, setSeries] = useState<{ month: string; incidents: number }[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    const [svcs, mm] = await Promise.all([
      fetchServices().catch(() => []),
      fetchMentalModels(serviceId).catch(() => ({ service: serviceId, mental_models: [], incidents_over_time: [] })),
    ]);
    setServices(svcs);
    setModels(mm.mental_models);
    setSeries(mm.incidents_over_time);
  }, [serviceId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await refreshMentalModels();
      await load();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090d16]">
      <Navbar />
      <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white">
              <Server className="h-6 w-6 text-emerald-400" />
              What DéjàDeploy has learned about {serviceId}
            </h1>
            <p className="mt-1 text-sm text-gray-400">
              Synthesized Hindsight mental models and incident trend for this microservice.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-2 rounded-xl border border-gray-700 bg-gray-900 px-4 py-2 text-xs font-semibold text-white hover:bg-gray-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Refresh Mental Models
          </button>
        </div>

        {/* Service tabs */}
        <div className="flex flex-wrap gap-2">
          {services.map((s) => (
            <Link
              key={s.id}
              href={`/services/${s.id}`}
              className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                s.id === serviceId
                  ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                  : "border-gray-800 bg-gray-900/60 text-gray-400 hover:text-white"
              }`}
            >
              {s.id}
            </Link>
          ))}
        </div>

        {/* Mental model cards */}
        <section className="grid gap-4 md:grid-cols-3">
          {models.map((mm) => (
            <div key={mm.id} className="rounded-2xl border border-gray-800 bg-gray-900/60 p-5">
              <div className="flex items-center gap-2 text-xs font-semibold text-emerald-400">
                <Brain className="h-4 w-4" />
                {mm.name}
              </div>
              <p className="mt-3 text-sm leading-relaxed text-gray-200">{mm.content || "Not yet synthesized."}</p>
              <div className="mt-4 text-[11px] text-gray-500">Query: {mm.source_query}</div>
            </div>
          ))}
        </section>

        {/* Incidents over time chart */}
        <section className="rounded-2xl border border-gray-800 bg-gray-900/60 p-6">
          <h2 className="text-sm font-semibold text-white">Incidents Over Time ({serviceId})</h2>
          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                <XAxis dataKey="month" stroke="#9ca3af" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#9ca3af" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c1220",
                    border: "1px solid #1f2937",
                    borderRadius: "0.75rem",
                    color: "#f3f4f6",
                  }}
                />
                <Bar dataKey="incidents" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </main>
    </div>
  );
}
