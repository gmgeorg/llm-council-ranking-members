import React from "react";
import { ResponsiveChord } from "@nivo/chord";
import { ResponsiveHeatMap } from "@nivo/heatmap";
import "./SimilarityHeatmap.css";

export default function SimilarityHeatmap({
  similarityData,
  useNormalizedEmbeddings,
  onToggleNormalization,
}) {
  if (!similarityData || !similarityData.models || similarityData.models.length < 2) {
    return null;
  }

  const { models, matrix } = similarityData;

  const handleToggle = () => {
    if (onToggleNormalization) {
      onToggleNormalization(!useNormalizedEmbeddings);
    }
  };

  // Format model names for display
  const formatModelName = (model) => {
    if (model === "human") return "You";
    const parts = model.split("/");
    const name = parts[parts.length - 1];
    return name.replace(":free", "");
  };

  // Special case: Only 2 models - show simple text format
  if (models.length === 2) {
    const similarity = matrix[0][1];
    const transformedValue = useNormalizedEmbeddings ? Math.exp(similarity) : similarity;
    const percentage = (transformedValue * 100).toFixed(1);

    return (
      <div className="similarity-heatmap">
        <div className="heatmap-header">
          <div>
            <h4 className="heatmap-title">Response Similarity</h4>
            <p className="stage-description">
              Add 3+ council members to see visual similarity diagrams.
            </p>
          </div>
          <div className="normalization-toggle">
            <label className="toggle-label">
              <input
                type="checkbox"
                checked={useNormalizedEmbeddings}
                onChange={handleToggle}
                className="toggle-checkbox"
              />
              <span className="toggle-slider"></span>
              <span className="toggle-text">Highlight differences</span>
            </label>
          </div>
        </div>
        <div className="two-model-similarity">
          <span className="model-name">{formatModelName(models[0])}</span>
          <span className="similarity-arrow">↔</span>
          <span className="model-name">{formatModelName(models[1])}</span>
          <span className="similarity-value">Similarity: {percentage}%</span>
        </div>
      </div>
    );
  }

  // Create keys array with formatted names
  const keys = models.map(formatModelName);

  // Convert similarity matrix to chord data format
  // Chord expects values where matrix[i][j] represents the flow from i to j
  // Since similarity is symmetric, we'll use the upper triangle and mirror it
  const chordData = matrix.map((row, i) =>
    row.map((value, j) => {
      // Exclude self-similarity (diagonal elements)
      if (i === j) {
        return 0;
      }
      // Apply normalization transformation if enabled
      const transformedValue = useNormalizedEmbeddings ? Math.exp(value) : value;
      // Scale by 100 to make the arcs more visible
      return Math.round(transformedValue * 100);
    })
  );

  // Helper function to transform similarity values consistently
  const transformValue = (value) => {
    if (value === null) return null;
    return useNormalizedEmbeddings ? Math.exp(value) : value;
  };

  // Convert similarity matrix to heatmap data format
  // Nivo heatmap expects data in format: [{ id: 'row1', data: [{ x: 'col1', y: value }, ...] }, ...]
  const heatmapData = keys.map((rowKey, i) => ({
    id: rowKey,
    data: keys.map((colKey, j) => {
      const rawValue = i === j ? null : matrix[i][j];
      return {
        x: colKey,
        y: transformValue(rawValue), // Apply transformation for display
      };
    }),
  }));

  return (
    <div className="similarity-heatmap">
      <div className="heatmap-header">
        <div>
          <h4 className="heatmap-title">Response Similarity</h4>
          <p className="stage-description">Higher values indicate greater similarity.</p>
        </div>
        <div className="normalization-toggle">
          <label className="toggle-label">
            <input
              type="checkbox"
              checked={useNormalizedEmbeddings}
              onChange={handleToggle}
              className="toggle-checkbox"
            />
            <span className="toggle-slider"></span>
            <span className="toggle-text">Highlight differences</span>
          </label>
        </div>
      </div>

      <div className="visualization-grid">
        {/* Chord Diagram */}
        <div className="viz-panel">
          {/* <h5 className="viz-subtitle">Response Similarity</h5> */}
          <div className="chord-container">
            <ResponsiveChord
              data={chordData}
              keys={keys}
              margin={{ top: 60, right: 60, bottom: 90, left: 60 }}
              valueFormat=".2f"
              padAngle={0.02}
              innerRadiusRatio={0.96}
              innerRadiusOffset={0.02}
              arcOpacity={1}
              arcBorderWidth={1}
              arcBorderColor={{
                from: "color",
                modifiers: [["darker", 0.4]],
              }}
              ribbonOpacity={0.5}
              ribbonBorderWidth={1}
              ribbonBorderColor={{
                from: "color",
                modifiers: [["darker", 0.4]],
              }}
              enableLabel={true}
              label="id"
              labelOffset={12}
              labelRotation={-90}
              labelTextColor={{
                from: "color",
                modifiers: [["darker", 1]],
              }}
              colors={{ scheme: "nivo" }}
              isInteractive={true}
              arcHoverOpacity={1}
              arcHoverOthersOpacity={0.25}
              ribbonHoverOpacity={0.75}
              ribbonHoverOthersOpacity={0.25}
              ribbonTooltip={({ ribbon }) => {
                const rawValue = ribbon.source.value / 100;
                const displayValue = useNormalizedEmbeddings ? rawValue : rawValue;
                return (
                  <div
                    style={{
                      background: "white",
                      padding: "8px 12px",
                      border: "1px solid #ccc",
                      borderRadius: "3px",
                      boxShadow: "0 2px 4px rgba(0,0,0,0.1)",
                      minWidth: "200px",
                    }}
                  >
                    <div style={{ fontSize: "11px", marginBottom: "4px" }}>
                      <strong>{ribbon.source.label}</strong> ↔{" "}
                      <strong>{ribbon.target.label}</strong>
                    </div>
                    <div style={{ fontSize: "13px" }}>
                      {useNormalizedEmbeddings ? "Weight" : "Similarity"}:{" "}
                      <strong>{displayValue.toFixed(2)}</strong>
                    </div>
                  </div>
                );
              }}
              legends={[
                {
                  anchor: "bottom",
                  direction: "row",
                  justify: false,
                  translateX: 0,
                  translateY: 70,
                  itemWidth: 80,
                  itemHeight: 14,
                  itemsSpacing: 0,
                  itemTextColor: "#999",
                  itemDirection: "left-to-right",
                  symbolSize: 12,
                  symbolShape: "circle",
                  effects: [
                    {
                      on: "hover",
                      style: {
                        itemTextColor: "#000",
                      },
                    },
                  ],
                },
              ]}
            />
          </div>
        </div>

        {/* Heatmap */}
        <div className="viz-panel">
          {/* <h5 className="viz-subtitle">Response Similarity</h5> */}
          <div className="heatmap-container">
            <ResponsiveHeatMap
              data={heatmapData}
              margin={{ top: 100, right: 60, bottom: 60, left: 100 }}
              valueFormat=">-.2f"
              axisTop={{
                tickSize: 5,
                tickPadding: 5,
                tickRotation: -90,
                legend: "",
                legendOffset: 46,
              }}
              axisLeft={{
                tickSize: 5,
                tickPadding: 5,
                tickRotation: 0,
                legend: "",
                legendPosition: "middle",
                legendOffset: -40,
              }}
              colors={{
                type: "sequential",
                scheme: "yellow_orange_red",
              }}
              emptyColor="var(--color-border)"
              borderColor={{
                from: "color",
                modifiers: [["darker", 0.4]],
              }}
              legends={[
                {
                  anchor: "bottom",
                  translateX: 0,
                  translateY: 30,
                  length: 400,
                  thickness: 8,
                  direction: "row",
                  tickPosition: "after",
                  tickSize: 3,
                  tickSpacing: 4,
                  tickOverlap: false,
                  title: "Similarity →",
                  titleAlign: "start",
                  titleOffset: 4,
                },
              ]}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
