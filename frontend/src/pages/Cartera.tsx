import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getPosiciones, getResumenCartera } from '@/services/api';
import type { Posicion } from '@/types/finance';
import { KPICard } from '@/components/dashboard/KPICard';
import { Button } from '@/components/ui/button';
import { 
  Select, 
  SelectContent, 
  SelectItem, 
  SelectTrigger, 
  SelectValue 
} from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Skeleton } from '@/components/ui/skeleton';
import { Briefcase, TrendingUp, TrendingDown, Wallet } from 'lucide-react';
import { cn } from '@/lib/utils';

const TIPOS = ['Acción', 'Cripto', 'ETF', 'Fondo'];
const BROKERS = ['Interactive Brokers', 'Degiro', 'Trade Republic', 'Binance', 'Coinbase'];

export default function Cartera() {
  const [soloAbiertas, setSoloAbiertas] = useState(true);
  const [tipoFilter, setTipoFilter] = useState<string>('all');
  const [brokerFilter, setBrokerFilter] = useState<string>('all');

  const { data: resumen, isLoading: loadingResumen } = useQuery({
    queryKey: ['resumen-cartera'],
    queryFn: getResumenCartera,
  });

  const { data: posiciones, isLoading: loadingPosiciones } = useQuery({
    queryKey: ['posiciones', soloAbiertas],
    queryFn: () => getPosiciones(soloAbiertas),
  });

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
    }).format(value);
  };

  const formatPercent = (value: number) => {
    return `${value >= 0 ? '+' : ''}${value.toFixed(2)}%`;
  };

  const filteredPosiciones = posiciones?.filter((pos: Posicion) => {
    if (tipoFilter !== 'all' && pos.tipo !== tipoFilter) return false;
    if (brokerFilter !== 'all' && pos.broker !== brokerFilter) return false;
    return true;
  }) ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Cartera de Inversiones</h1>
        <p className="text-muted-foreground">Seguimiento de tu portfolio</p>
      </div>

      {/* KPIs */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {loadingResumen ? (
          <>
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
          </>
        ) : resumen && (
          <>
            <KPICard
              title="Valor Actual"
              value={formatCurrency(resumen.valor_actual)}
              icon={<Briefcase className="w-6 h-6" />}
            />
            <KPICard
              title="Coste Total"
              value={formatCurrency(resumen.coste_total)}
              icon={<Wallet className="w-6 h-6" />}
            />
            <KPICard
              title="PnL Total"
              value={formatCurrency(resumen.pnl_total)}
              icon={resumen.pnl_total >= 0 ? <TrendingUp className="w-6 h-6" /> : <TrendingDown className="w-6 h-6" />}
              trend={resumen.pnl_total >= 0 ? 'up' : 'down'}
            />
            <KPICard
              title="Rentabilidad"
              value={formatPercent(resumen.pnl_porcentaje)}
              trend={resumen.pnl_porcentaje >= 0 ? 'up' : 'down'}
            />
          </>
        )}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-4 p-4 rounded-xl bg-card border border-border">
        <div className="flex items-center gap-2">
          <Switch 
            id="solo-abiertas" 
            checked={soloAbiertas}
            onCheckedChange={setSoloAbiertas}
          />
          <Label htmlFor="solo-abiertas">Solo posiciones abiertas</Label>
        </div>

        <Select value={tipoFilter} onValueChange={setTipoFilter}>
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Tipo" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos los tipos</SelectItem>
            {TIPOS.map((tipo) => (
              <SelectItem key={tipo} value={tipo}>{tipo}</SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select value={brokerFilter} onValueChange={setBrokerFilter}>
          <SelectTrigger className="w-48">
            <SelectValue placeholder="Broker" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos los brokers</SelectItem>
            {BROKERS.map((broker) => (
              <SelectItem key={broker} value={broker}>{broker}</SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Button 
          variant="outline" 
          onClick={() => {
            setTipoFilter('all');
            setBrokerFilter('all');
          }}
        >
          Limpiar
        </Button>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-border overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50">
              <TableHead>Ticker</TableHead>
              <TableHead>Nombre</TableHead>
              <TableHead>Tipo</TableHead>
              <TableHead>Broker</TableHead>
              <TableHead className="text-right">Cantidad</TableHead>
              <TableHead className="text-right">P. Compra</TableHead>
              <TableHead className="text-right">P. Actual</TableHead>
              <TableHead className="text-right">Valor</TableHead>
              <TableHead className="text-right">PnL</TableHead>
              <TableHead className="text-right">PnL %</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loadingPosiciones ? (
              <TableRow>
                <TableCell colSpan={10} className="text-center py-8">
                  Cargando...
                </TableCell>
              </TableRow>
            ) : filteredPosiciones.length === 0 ? (
              <TableRow>
                <TableCell colSpan={10} className="text-center py-8 text-muted-foreground">
                  No hay posiciones
                </TableCell>
              </TableRow>
            ) : (
              filteredPosiciones.map((pos: Posicion) => (
                <TableRow key={pos.id} className="hover:bg-muted/30">
                  <TableCell className="font-mono font-semibold">{pos.ticker}</TableCell>
                  <TableCell>{pos.nombre}</TableCell>
                  <TableCell>
                    <span className="px-2 py-1 text-xs rounded-md bg-secondary">
                      {pos.tipo}
                    </span>
                  </TableCell>
                  <TableCell>{pos.broker}</TableCell>
                  <TableCell className="text-right font-mono">{pos.cantidad}</TableCell>
                  <TableCell className="text-right font-mono">{formatCurrency(pos.precio_compra)}</TableCell>
                  <TableCell className="text-right font-mono">{formatCurrency(pos.precio_actual)}</TableCell>
                  <TableCell className="text-right font-mono font-semibold">
                    {formatCurrency(pos.valor_actual)}
                  </TableCell>
                  <TableCell className={cn(
                    "text-right font-mono font-semibold",
                    pos.pnl >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {formatCurrency(pos.pnl)}
                  </TableCell>
                  <TableCell className={cn(
                    "text-right font-mono font-semibold",
                    pos.pnl_porcentaje >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {formatPercent(pos.pnl_porcentaje)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
