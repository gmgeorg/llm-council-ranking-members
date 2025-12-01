import { ResponsiveBar } from "@nivo/bar";
import "./Stage2PLRankings.css";

export default function Stage2PLRankings({ plRankings }) {
  if (!plRankings || plRankings.length === 0) {
    return null;
  }

  // Format model name for display
  const formatModelName = (model) => {
    if (model === "human") return "You";
    return model.split("/")[1] || model;
  };

  // Prepare data for the chart
  const chartData = plRankings.map((ranking) => ({
    model: formatModelName(ranking.model),
    probability: ranking.probability ?? 0,
    rank: ranking.rank,
  }));

  // Sort by probability (ascending for display - top rank at top)
  chartData.sort((a, b) => (a.probability ?? 0) - (b.probability ?? 0));

  return (
    <div className="pl-rankings">
      <h4>Rankings</h4>
      <p className="stage-description">
        Pair-wise strength ranking method that considers how models compare to each other. Higher
        scores indicate stronger performance (higher is better).
      </p>

      {/* Table View */}
      <table className="pl-rankings-table">
        <thead>
          <tr>
            <th>Rank</th>
            <th>Model</th>
            <th>Score</th>
            <th>Vote Count</th>
          </tr>
        </thead>
        <tbody>
          {plRankings.map((ranking) => (
            <tr key={ranking.rank}>
              <td className="rank-cell">#{ranking.rank}</td>
              <td className="model-cell">{formatModelName(ranking.model)}</td>
              <td className="probability-cell">
                {ranking.probability ? `${(ranking.probability * 100).toFixed(1)}%` : "N/A"}
              </td>
              <td className="count-cell">{ranking.rankings_count}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Chart Visualization */}
      <div className="pl-chart-container">
        <h5>Response Comparison</h5>
        <div style={{ height: "300px" }}>
          <ResponsiveBar
            data={chartData}
            keys={["probability"]}
            indexBy="model"
            layout="horizontal"
            margin={{ top: 20, right: 30, bottom: 40, left: 120 }}
            padding={0.3}
            colors={["#FFC300"]}
            borderRadius={4}
            axisTop={null}
            axisRight={null}
            axisBottom={{
              tickSize: 5,
              tickPadding: 5,
              tickRotation: 0,
              legend: "Score",
              legendPosition: "middle",
              legendOffset: 32,
              format: (value) => `${(value * 100).toFixed(1)}%`,
            }}
            axisLeft={{
              tickSize: 5,
              tickPadding: 5,
              tickRotation: 0,
              legend: "",
              legendPosition: "middle",
              legendOffset: -100,
            }}
            labelSkipWidth={12}
            labelSkipHeight={12}
            labelTextColor="#000000"
            labelFormat={(value) => `${(value * 100).toFixed(1)}%`}
            theme={{
              axis: {
                ticks: {
                  text: {
                    fill: "var(--color-text-primary)",
                  },
                },
                legend: {
                  text: {
                    fill: "var(--color-text-primary)",
                  },
                },
              },
            }}
            tooltip={({ indexValue, value }) => (
              <div
                style={{
                  background: "white",
                  padding: "9px 12px",
                  border: "1px solid #ccc",
                  borderRadius: "4px",
                }}
              >
                <strong>{indexValue}</strong>
                <br />
                Probability: ({(value * 100).toFixed(1)}%)
              </div>
            )}
            role="application"
            ariaLabel="Model probability comparison bar chart"
          />
        </div>
      </div>
    </div>
  );
}
