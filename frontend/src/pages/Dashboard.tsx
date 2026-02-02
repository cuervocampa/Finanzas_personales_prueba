import { useQuery } from '@tanstack/react-query';
import { Wallet, TrendingUp, TrendingDown, PiggyBank } from 'lucide-react';
import { KPICard } from '@/components/dashboard/KPICard';
import { MonthlyChart } from '@/components/dashboard/MonthlyChart';
import { CategoryChart } from '@/components/dashboard/CategoryChart';
import { EntityBalances } from '@/components/dashboard/EntityBalances';
import { getResumenMensual, getResumenCategorias, getResumenEntidades } from '@/services/api';
import { Skeleton } from '@/components/ui/skeleton';

export default function Dashboard() {
  const { data: mensual, isLoading: loadingMensual } = useQuery({
    queryKey: ['resumen-mensual'],
    queryFn: getResumenMensual,
  });

  const { data: categorias, isLoading: loadingCategorias } = useQuery({
    queryKey: ['resumen-categorias'],
    queryFn: getResumenCategorias,
  });

  const { data: entidades, isLoading: loadingEntidades } = useQuery({
    queryKey: ['resumen-entidades'],
    queryFn: getResumenEntidades,
  });

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
      maximumFractionDigits: 0,
    }).format(value);
  };

  // Calculate KPIs from monthly data
  const currentMonth = mensual?.[mensual.length - 1];
  const previousMonth = mensual?.[mensual.length - 2];
  const patrimonio = entidades?.reduce((sum, e) => sum + e.saldo, 0) ?? 0;

  const ahorroTrend = currentMonth && previousMonth 
    ? ((currentMonth.ahorro - previousMonth.ahorro) / Math.abs(previousMonth.ahorro || 1)) * 100
    : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">Resumen de tus finanzas personales</p>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {loadingEntidades ? (
          <Skeleton className="h-32" />
        ) : (
          <KPICard
            title="Patrimonio Total"
            value={formatCurrency(patrimonio)}
            icon={<Wallet className="w-6 h-6" />}
          />
        )}
        
        {loadingMensual ? (
          <>
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
          </>
        ) : (
          <>
            <KPICard
              title="Ingresos del Mes"
              value={formatCurrency(currentMonth?.ingresos ?? 0)}
              icon={<TrendingUp className="w-6 h-6" />}
              trend="up"
            />
            <KPICard
              title="Gastos del Mes"
              value={formatCurrency(Math.abs(currentMonth?.gastos ?? 0))}
              icon={<TrendingDown className="w-6 h-6" />}
              trend="down"
            />
            <KPICard
              title="Ahorro del Mes"
              value={formatCurrency(currentMonth?.ahorro ?? 0)}
              icon={<PiggyBank className="w-6 h-6" />}
              trend={ahorroTrend >= 0 ? 'up' : 'down'}
              trendValue={`${ahorroTrend >= 0 ? '+' : ''}${ahorroTrend.toFixed(1)}%`}
              subtitle="vs mes anterior"
            />
          </>
        )}
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        {loadingMensual ? (
          <Skeleton className="h-96" />
        ) : (
          <MonthlyChart data={mensual ?? []} />
        )}
        
        {loadingCategorias ? (
          <Skeleton className="h-96" />
        ) : (
          <CategoryChart data={categorias ?? []} />
        )}
      </div>

      {/* Entity Balances */}
      {loadingEntidades ? (
        <Skeleton className="h-64" />
      ) : (
        <EntityBalances data={entidades ?? []} />
      )}
    </div>
  );
}
