'use client';

import React, { useState, useEffect } from 'react';
import { ModelComparisonData, getModelComparison } from '@/services/aiService';
import {
  Brain,
  CheckCircle2,
  AlertTriangle,
  Scale,
  Activity,
  Layers,
  HelpCircle,
  TrendingUp,
  ShieldCheck,
} from 'lucide-react';

interface Props {
  exchange: string;
  symbol: string;
  horizon: string;
  prediction?: any;
}

export function ModelValidationComparison({ exchange, symbol, horizon, prediction }: Props) {
  const [data, setData] = useState<ModelComparisonData | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await getModelComparison(exchange, symbol, horizon);
        if (active && res) {
          setData(res);
        }
      } catch (err) {
        console.debug('Failed to fetch model comparison', err);
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [exchange, symbol, horizon]);

  const reliability = prediction?.reliability_status || 'PENDING';
  const disagreement: number | null = typeof prediction?.model_disagreement === 'number' ? prediction.model_disagreement : null;
  const oofBrier = prediction?.brier_score ?? prediction?.oof_brier_score;
  const oofEce = prediction?.expected_calibration_error ?? prediction?.oof_ece;
  const metaWeights = prediction?.meta_weights;

  const getReliabilityBadge = (status: string) => {
    switch (status) {
      case 'AVAILABLE':
        return {
          bg: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
          text: 'AVAILABLE (CONVERGENT)',
          desc: 'High consensus across models with low calibration error.',
        };
      case 'MODEL_DISAGREEMENT':
        return {
          bg: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
          text: 'MODEL DISAGREEMENT',
          desc: 'Base models diverge in direction; system forced neutral/sideways fallback.',
        };
      case 'HIGH_VOLATILITY':
        return {
          bg: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
          text: 'HIGH VOLATILITY REGIME',
          desc: 'Heightened ATR/volatility detected; confidence penalized for safety.',
        };
      case 'LOW_RELIABILITY':
        return {
          bg: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
          text: 'LOW RELIABILITY',
          desc: 'Probabilities close to 33% uniform prior. Weak predictive edge.',
        };
      default:
        return {
          bg: 'bg-slate-700/50 text-slate-300 border-slate-600',
          text: status,
          desc: 'Evaluation pending or limited historical data.',
        };
    }
  };

  const badge = getReliabilityBadge(reliability);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-sm space-y-6">
      {/* Header & Reliability Badge */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            <Layers size={20} />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              Walk-Forward Multi-Model Validation & Calibration
              <span className="text-[10px] px-2 py-0.5 rounded bg-indigo-950/60 text-indigo-300 border border-indigo-800/50">
                Phase 5.1
              </span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Empirical out-of-fold cross-validation with horizon embargoes on genuine historical candles.
            </p>
          </div>
        </div>

        {/* Reliability Status Pill */}
        <div className="flex items-center gap-2">
          <div className={`px-3 py-1 rounded-lg border text-xs font-mono font-medium flex items-center gap-1.5 ${badge.bg}`}>
            <span className="w-2 h-2 rounded-full bg-current animate-pulse" />
            <span>{badge.text}</span>
          </div>
        </div>
      </div>

      {/* Calibration & Disagreement Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-700/40">
          <div className="text-[11px] text-slate-400 font-medium flex items-center gap-1">
            <Scale size={13} className="text-blue-400" />
            <span>Model Disagreement</span>
          </div>
          <div className="text-lg font-bold font-mono text-slate-100 mt-1">
            {disagreement !== null ? disagreement.toFixed(3) : 'N/A'}
          </div>
          <div className="text-[10px] text-slate-400 mt-0.5">
            {disagreement === null ? 'Not computed' : disagreement > 0.35 ? 'High divergence (>0.35)' : 'Acceptable alignment'}
          </div>
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-700/40">
          <div className="text-[11px] text-slate-400 font-medium flex items-center gap-1">
            <Activity size={13} className="text-emerald-400" />
            <span>Expected Calib. Error (ECE)</span>
          </div>
          <div className="text-lg font-bold font-mono text-emerald-400 mt-1">
            {oofEce !== undefined && oofEce !== null ? `${(oofEce * 100).toFixed(2)}%` : 'N/A'}
          </div>
          <div className="text-[10px] text-slate-400 mt-0.5">
            Probability reliability metric
          </div>
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-700/40">
          <div className="text-[11px] text-slate-400 font-medium flex items-center gap-1">
            <Brain size={13} className="text-purple-400" />
            <span>OOF Brier Score</span>
          </div>
          <div className="text-lg font-bold font-mono text-purple-400 mt-1">
            {oofBrier !== undefined && oofBrier !== null ? oofBrier.toFixed(4) : 'N/A'}
          </div>
          <div className="text-[10px] text-slate-400 mt-0.5">
            Lower is better. A model with no skill scores about 0.667 (3 classes)
          </div>
        </div>

        <div className="p-3 rounded-lg bg-slate-800/40 border border-slate-700/40">
          <div className="text-[11px] text-slate-400 font-medium flex items-center gap-1">
            <CheckCircle2 size={13} className="text-cyan-400" />
            <span>Stacking Consensus Blend</span>
          </div>
          <div className="text-xs font-mono text-slate-200 mt-1.5 flex gap-2">
            <span>RF: <strong className="text-cyan-400">{metaWeights ? `${Math.round(metaWeights.rf * 100)}%` : 'N/A'}</strong></span>
            <span>GB: <strong className="text-cyan-400">{metaWeights ? `${Math.round(metaWeights.gb * 100)}%` : 'N/A'}</strong></span>
            <span>LR: <strong className="text-cyan-400">{metaWeights ? `${Math.round(metaWeights.lr * 100)}%` : 'N/A'}</strong></span>
          </div>
          <div className="text-[10px] text-slate-400 mt-1">
            Meta-learner dynamic weights
          </div>
        </div>
      </div>

      {/* Plain-language result: does the model beat a simple baseline on unseen data? */}
      {data?.models && data.models.length > 0 && (() => {
        const base = data.models.find((m) => m.model_name === 'NaiveBaseline' || m.model_name.toLowerCase().includes('naive'));
        const main = data.models.find((m) => m.model_name === 'TradeMindEnsemble');
        if (!base || !main || typeof base.brier_score !== 'number' || typeof main.brier_score !== 'number') return null;
        const better = main.brier_score < base.brier_score - 0.005;
        const accEdge = (main.accuracy - base.accuracy) * 100;
        return (
          <div className={`p-3 rounded-lg border text-xs leading-relaxed ${better ? 'bg-emerald-500/10 border-emerald-500/25 text-emerald-200' : 'bg-amber-500/10 border-amber-500/25 text-amber-200'}`}>
            <strong>{better ? 'Model beats the simple baseline on unseen data.' : 'Model does NOT clearly beat the simple baseline on unseen data.'}</strong>{' '}
            On {data.test_samples ?? data.sample_size} test days the forecast model (RF+GB+LR blend) scored Brier {main.brier_score.toFixed(3)} vs {base.brier_score.toFixed(3)} for the baseline, with accuracy {accEdge >= 0 ? '+' : ''}{accEdge.toFixed(1)} points {accEdge >= 0 ? 'above' : 'below'} it.
            {better ? ' This is one stock and one period, so it is not a guarantee.' : ' Treat this forecast as low value for this stock.'}
          </div>
        );
      })()}

      {/* Model Comparison Table */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs text-slate-400">
          <div className="flex items-center gap-3">
            <span>Evaluation Horizon: <strong className="text-slate-200">{horizon.toUpperCase()}</strong></span>
            {data?.train_samples && (
              <span>Train: <strong className="text-slate-200">{data.train_samples} bars</strong> ({data.train_date_range?.start} → {data.train_date_range?.end})</span>
            )}
            {data?.test_samples && (
              <span>Test: <strong className="text-slate-200">{data.test_samples} bars</strong> ({data.test_date_range?.start} → {data.test_date_range?.end})</span>
            )}
          </div>
          {loading && <span className="text-indigo-400 animate-pulse font-mono">Running Chronological Walk-Forward...</span>}
        </div>

        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full text-left text-xs text-slate-300">
            <thead className="bg-slate-800/70 text-[11px] uppercase tracking-wider text-slate-400 font-semibold border-b border-slate-700/60">
              <tr>
                <th className="py-2.5 px-3">Model Architecture</th>
                <th className="py-2.5 px-3 text-right">Accuracy</th>
                <th className="py-2.5 px-3 text-right">Balanced Acc</th>
                <th className="py-2.5 px-3 text-right">F1 (Weighted)</th>
                <th className="py-2.5 px-3 text-right">Brier Score ↓</th>
                <th className="py-2.5 px-3 text-right">ECE (Calib) ↓</th>
                <th className="py-2.5 px-3 text-right">Directional Acc</th>
                <th className="py-2.5 px-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 font-mono">
              {data?.models && data.models.length > 0 ? (
                data.models.map((m) => {
                  const isStacking = m.model_name === 'StackingConsensusModel';
                  const isEnsemble = m.model_name === 'TradeMindEnsemble';
                  return (
                    <tr
                      key={m.model_name}
                      className={`hover:bg-slate-800/40 transition-colors ${
                        isStacking
                          ? 'bg-indigo-950/20 font-semibold text-slate-100 border-l-2 border-l-indigo-500'
                          : ''
                      }`}
                    >
                      <td className="py-2.5 px-3 font-sans flex items-center gap-2">
                        {isStacking && <span className="w-1.5 h-1.5 rounded-full bg-indigo-400" />}
                        <span>{m.model_name}</span>
                        {isStacking && (
                          <span className="text-[9px] px-1.5 py-0.2 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-mono">
                            LEARNED META-LEARNER (TEST ONLY)
                          </span>
                        )}
                        {isEnsemble && (
                          <span className="text-[9px] px-1.5 py-0.2 rounded bg-slate-700 text-slate-300 font-mono">
                            USED FOR FORECAST (RF+GB+LR BLEND)
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {(m.accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {(m.balanced_accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {m.f1_weighted !== undefined && m.f1_weighted !== null
                          ? (m.f1_weighted * 100).toFixed(1) + '%'
                          : '-'}
                      </td>
                      <td className="py-2.5 px-3 text-right text-purple-300">
                        {m.brier_score !== undefined && m.brier_score !== null ? m.brier_score.toFixed(4) : '-'}
                      </td>
                      <td className="py-2.5 px-3 text-right text-emerald-300">
                        {m.expected_calibration_error !== undefined && m.expected_calibration_error !== null
                          ? `${(m.expected_calibration_error * 100).toFixed(2)}%`
                          : '-'}
                      </td>
                      <td className="py-2.5 px-3 text-right text-cyan-300">
                        {m.directional_accuracy !== undefined && m.directional_accuracy !== null
                          ? `${(m.directional_accuracy * 100).toFixed(1)}%`
                          : '-'}
                      </td>
                      <td className="py-2.5 px-3 text-center font-sans">
                        {isStacking ? (
                          <span className="text-[10px] text-emerald-400 flex items-center justify-center gap-1">
                            <ShieldCheck size={12} /> Calibrated
                          </span>
                        ) : (
                          <span className="text-[10px] text-slate-400">Benchmarked</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan={8} className="py-4 text-center text-slate-500 font-sans">
                    {loading ? 'Evaluating models on past data (first run can take about a minute)...' : 'Model comparison is not available right now. Try again in a moment.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Safety & Compliance Card */}
      <div className="p-3 rounded-lg bg-blue-950/20 border border-blue-900/30 flex items-start gap-2.5 text-xs text-blue-300/90 leading-relaxed">
        <HelpCircle size={16} className="text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-200">SEBI & Quantitative Research Integrity:</strong> All model outputs represent non-discretionary statistical inferences computed on historical data. Predictions are bounded by out-of-fold calibration and never guaranteed. Antigravity/TradeMind AI acts strictly as a decision-support and educational tool and does not execute broker trades automatically.
        </div>
      </div>
    </div>
  );
}
