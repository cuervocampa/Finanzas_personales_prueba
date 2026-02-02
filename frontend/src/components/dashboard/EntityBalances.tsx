import type { ResumenEntidad } from '@/types/finance';
import { Building2 } from 'lucide-react';
import { cn } from '@/lib/utils';

interface EntityBalancesProps {
  data: ResumenEntidad[];
}

export function EntityBalances({ data }: EntityBalancesProps) {
  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
      maximumFractionDigits: 2,
    }).format(value);
  };

  const total = data.reduce((sum, e) => sum + e.saldo, 0);

  return (
    <div className="rounded-xl bg-card border border-border p-6 animate-slide-up">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold">Saldos por Entidad</h3>
        <span className="text-sm text-muted-foreground">
          Total: <span className="font-semibold text-foreground">{formatCurrency(total)}</span>
        </span>
      </div>
      <div className="space-y-3">
        {data.map((entity) => (
          <div 
            key={entity.entidad}
            className="flex items-center justify-between p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center">
                <Building2 className="w-5 h-5 text-primary" />
              </div>
              <span className="font-medium">{entity.entidad}</span>
            </div>
            <span className={cn(
              "font-semibold",
              entity.saldo >= 0 ? "text-gain" : "text-loss"
            )}>
              {formatCurrency(entity.saldo)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
