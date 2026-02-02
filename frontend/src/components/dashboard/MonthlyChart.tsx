import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer,
  Legend 
} from 'recharts';
import type { ResumenMensual } from '@/types/finance';

interface MonthlyChartProps {
  data: ResumenMensual[];
}

export function MonthlyChart({ data }: MonthlyChartProps) {
  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
      maximumFractionDigits: 0,
    }).format(value);
  };

  return (
    <div className="rounded-xl bg-card border border-border p-6 animate-slide-up">
      <h3 className="text-lg font-semibold mb-4">Evolución Mensual</h3>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
            <XAxis 
              dataKey="mes" 
              stroke="hsl(var(--muted-foreground))"
              fontSize={12}
            />
            <YAxis 
              stroke="hsl(var(--muted-foreground))"
              fontSize={12}
              tickFormatter={formatCurrency}
            />
            <Tooltip 
              contentStyle={{
                backgroundColor: 'hsl(var(--card))',
                border: '1px solid hsl(var(--border))',
                borderRadius: '8px',
              }}
              labelStyle={{ color: 'hsl(var(--foreground))' }}
              formatter={(value: number) => formatCurrency(value)}
            />
            <Legend />
            <Line 
              type="monotone" 
              dataKey="ingresos" 
              stroke="hsl(var(--gain))" 
              strokeWidth={2}
              dot={{ fill: 'hsl(var(--gain))' }}
              name="Ingresos"
            />
            <Line 
              type="monotone" 
              dataKey="gastos" 
              stroke="hsl(var(--loss))" 
              strokeWidth={2}
              dot={{ fill: 'hsl(var(--loss))' }}
              name="Gastos"
            />
            <Line 
              type="monotone" 
              dataKey="ahorro" 
              stroke="hsl(var(--primary))" 
              strokeWidth={2}
              dot={{ fill: 'hsl(var(--primary))' }}
              name="Ahorro"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
