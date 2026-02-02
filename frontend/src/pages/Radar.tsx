import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { searchTicker, getTickerPrice } from '@/services/api';
import type { TickerSearch, TickerPrice } from '@/types/finance';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Search, TrendingUp, TrendingDown, Loader2 } from 'lucide-react';
import { cn } from '@/lib/utils';

export default function Radar() {
  const [query, setQuery] = useState('');
  const [selectedTicker, setSelectedTicker] = useState<string | null>(null);

  const { data: searchResults, isLoading: searching } = useQuery({
    queryKey: ['ticker-search', query],
    queryFn: () => searchTicker(query),
    enabled: query.length >= 2,
  });

  const { data: priceData, isLoading: loadingPrice } = useQuery({
    queryKey: ['ticker-price', selectedTicker],
    queryFn: () => getTickerPrice(selectedTicker!),
    enabled: !!selectedTicker,
  });

  const formatCurrency = (value: number, currency: string) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: currency,
    }).format(value);
  };

  const formatPercent = (value: number) => {
    return `${value >= 0 ? '+' : ''}${value.toFixed(2)}%`;
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Radar de Empresas</h1>
        <p className="text-muted-foreground">Busca y consulta precios en tiempo real</p>
      </div>

      <div className="max-w-2xl space-y-6">
        {/* Search */}
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
          <Input
            className="pl-10 h-12 text-lg"
            placeholder="Buscar por ticker o nombre..."
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedTicker(null);
            }}
          />
        </div>

        {/* Search Results */}
        {searching && (
          <div className="flex items-center gap-2 text-muted-foreground">
            <Loader2 className="w-4 h-4 animate-spin" />
            Buscando...
          </div>
        )}

        {searchResults && searchResults.length > 0 && !selectedTicker && (
          <div className="rounded-xl border border-border overflow-hidden">
            {searchResults.map((result: TickerSearch) => (
              <button
                key={result.symbol}
                onClick={() => setSelectedTicker(result.symbol)}
                className="w-full flex items-center justify-between p-4 hover:bg-muted/50 transition-colors border-b border-border last:border-0"
              >
                <div className="text-left">
                  <p className="font-mono font-semibold">{result.symbol}</p>
                  <p className="text-sm text-muted-foreground">{result.name}</p>
                </div>
                <span className="text-sm text-muted-foreground">{result.exchange}</span>
              </button>
            ))}
          </div>
        )}

        {query.length >= 2 && searchResults?.length === 0 && !searching && (
          <p className="text-muted-foreground">No se encontraron resultados</p>
        )}

        {/* Price Display */}
        {selectedTicker && (
          <div className="rounded-xl bg-card border border-border p-6 animate-fade-in">
            {loadingPrice ? (
              <div className="flex items-center justify-center gap-2 py-8">
                <Loader2 className="w-6 h-6 animate-spin" />
                <span>Cargando precio...</span>
              </div>
            ) : priceData && (
              <div className="space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <h2 className="text-2xl font-bold font-mono">{priceData.symbol}</h2>
                    <p className="text-muted-foreground">Precio actual</p>
                  </div>
                  <div className={cn(
                    "flex items-center gap-1 px-3 py-1 rounded-full text-sm font-medium",
                    priceData.change >= 0 ? "bg-gain-soft text-gain" : "bg-loss-soft text-loss"
                  )}>
                    {priceData.change >= 0 ? (
                      <TrendingUp className="w-4 h-4" />
                    ) : (
                      <TrendingDown className="w-4 h-4" />
                    )}
                    {formatPercent(priceData.change_percent)}
                  </div>
                </div>

                <div className="flex items-baseline gap-4">
                  <span className="text-5xl font-bold">
                    {formatCurrency(priceData.price, priceData.currency)}
                  </span>
                  <span className={cn(
                    "text-lg font-medium",
                    priceData.change >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {priceData.change >= 0 ? '+' : ''}{formatCurrency(priceData.change, priceData.currency)}
                  </span>
                </div>

                <Button 
                  variant="outline" 
                  onClick={() => {
                    setSelectedTicker(null);
                    setQuery('');
                  }}
                >
                  Nueva búsqueda
                </Button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
