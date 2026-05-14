import Big from "big.js";

interface Props {
  percent: number | string; // 0..1
  size?: number;
  stroke?: number;
  color?: string;
}

export function GoalProgressRing({
  percent,
  size = 120,
  stroke = 10,
  color = "#10b981",
}: Props) {
  const pct = Math.max(0, Math.min(1, Number(new Big(percent).toFixed(4))));
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const dash = c * pct;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke="var(--tg-theme-hint-color, #ccc)"
        strokeOpacity={0.25}
        strokeWidth={stroke}
      />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeDasharray={`${dash} ${c}`}
        strokeLinecap="round"
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
      <text
        x="50%"
        y="50%"
        textAnchor="middle"
        dominantBaseline="central"
        fontSize={size * 0.18}
        fontWeight={600}
        fill="var(--tg-theme-text-color, #000)"
      >
        {Math.round(pct * 100)}%
      </text>
    </svg>
  );
}
