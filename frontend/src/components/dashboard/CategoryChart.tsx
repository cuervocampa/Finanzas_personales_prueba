import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import type { ResumenCategoria } from '@/types/finance';

interface CategoryChartProps {
  data: ResumenCategoria[];
}

const COLORS = [
  'hsl(var(--chart-1))',
  'hsl(var(--chart-2))',
  'hsl(var(--chart-3))',
  'hsl(var(--chart-4))',
  'hsl(var(--chart-5))',
  'hsl(var(--chart-6))',
];

export function CategoryChart({ data }: CategoryChartProps) {
  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
      maximumFractionDigits: 0,
    }).format(Math.abs(value));
  };

  // Calculate total for percentage
  const total = data.reduce((sum, item) => sum + Math.abs(item.total), 0);
  
  const chartData = data.map(item => ({
    ...item,
    displayTotal: Math.abs(item.total),
    percent: total > 0 ? (Math.abs(item.total) / total) * 100 : 0,
  }));

  return (
    <div className="rounded-xl bg-card border border-border p-6 animate-slide-up">
      <h3 className="text-lg font-semibold mb-4">Distribución por Categoría</h3>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={60}
              outerRadius={100}
              paddingAngle={2}
              dataKey="displayTotal"
              nameKey="categoria"
            >
              {chartData.map((_, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip 
              contentStyle={{
                backgroundColor: 'hsl(var(--card))',
                border: '1px solid hsl(var(--border))',
                borderRadius: '8px',
              }}
              formatter={(value: number, name: string) => [formatCurrency(value), name]}
            />
            <Legend 
              formatter={(value) => {
                const item = chartData.find(d => d.categoria === value);
                return `${value} (${item?.percent.toFixed(1) ?? 0}%)`;
              }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
