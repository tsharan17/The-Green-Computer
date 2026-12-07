import PlanMeasured from "../components/PlanMeasured";
import VerifyPanel from "../components/VerifyPanel";
import type { HardwareProfile, ModelProfile, OptimisationResult, ProjectSpec } from "../types";

export default function VerifyPage({
  projectId,
  res,
  spec,
  devices,
  models,
  onChanged,
}: {
  projectId: number;
  res: OptimisationResult | null;
  spec: ProjectSpec;
  devices: HardwareProfile[];
  models: ModelProfile[];
  onChanged: () => void;
}) {
  return (
    <div className="verify-page">
      <PlanMeasured projectId={projectId} res={res} spec={spec} devices={devices} models={models} />
      <details className="verify-add">
        <summary className="panel"><h2>Add real measurements</h2></summary>
        <p className="hint">
          Predictions are only as good as the data behind them. Add real measurements (from your own board, a benchmark
          run or a GPU job) and we compare them with our predictions. If the corrected model predicts held-out
          measurements better, we start using it, and the ranges around every number get tighter. We never apply a
          correction that does not earn its place.
        </p>
        <VerifyPanel devices={devices} models={models} onChanged={onChanged} />
      </details>
    </div>
  );
}
