import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { 
  getMovimientos, 
  createMovimiento, 
  updateMovimiento, 
  deleteMovimiento 
} from '@/services/api';
import type { Movimiento, MovimientosFilters } from '@/types/finance';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { 
  Select, 
  SelectContent, 
  SelectItem, 
  SelectTrigger, 
  SelectValue 
} from '@/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { Label } from '@/components/ui/label';
import { Plus, Trash2, ChevronLeft, ChevronRight, Pencil, Check, X } from 'lucide-react';
import { toast } from 'sonner';
import { cn } from '@/lib/utils';

const ENTIDADES = ['ING', 'Revolut', 'Bankinter', 'BBVA', 'Santander', 'CaixaBank'];
const CATEGORIAS = ['Alimentación', 'Transporte', 'Ocio', 'Salud', 'Hogar', 'Nómina', 'Inversiones', 'Otros'];

export default function Movimientos() {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<MovimientosFilters>({ page: 1, limit: 20 });
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingCategoria, setEditingCategoria] = useState('');
  const [newMovimiento, setNewMovimiento] = useState({
    fecha: new Date().toISOString().split('T')[0],
    descripcion: '',
    importe: 0,
    categoria: '',
    entidad: '',
  });

  const { data, isLoading } = useQuery({
    queryKey: ['movimientos', filters],
    queryFn: () => getMovimientos(filters),
  });

  const createMutation = useMutation({
    mutationFn: createMovimiento,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['movimientos'] });
      setDialogOpen(false);
      toast.success('Movimiento creado');
      setNewMovimiento({
        fecha: new Date().toISOString().split('T')[0],
        descripcion: '',
        importe: 0,
        categoria: '',
        entidad: '',
      });
    },
    onError: () => toast.error('Error al crear movimiento'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Movimiento> }) => 
      updateMovimiento(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['movimientos'] });
      setEditingId(null);
      toast.success('Categoría actualizada');
    },
    onError: () => toast.error('Error al actualizar'),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteMovimiento,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['movimientos'] });
      toast.success('Movimiento eliminado');
    },
    onError: () => toast.error('Error al eliminar'),
  });

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
    }).format(value);
  };

  const handleSaveCategoria = (id: number) => {
    updateMutation.mutate({ id, data: { categoria: editingCategoria } });
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Movimientos</h1>
          <p className="text-muted-foreground">Gestiona tus transacciones</p>
        </div>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="w-4 h-4 mr-2" />
              Nuevo Movimiento
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Crear Movimiento</DialogTitle>
            </DialogHeader>
            <div className="grid gap-4 py-4">
              <div className="grid gap-2">
                <Label>Fecha</Label>
                <Input
                  type="date"
                  value={newMovimiento.fecha}
                  onChange={(e) => setNewMovimiento({ ...newMovimiento, fecha: e.target.value })}
                />
              </div>
              <div className="grid gap-2">
                <Label>Descripción</Label>
                <Input
                  value={newMovimiento.descripcion}
                  onChange={(e) => setNewMovimiento({ ...newMovimiento, descripcion: e.target.value })}
                  placeholder="Descripción del movimiento"
                />
              </div>
              <div className="grid gap-2">
                <Label>Importe (negativo = gasto)</Label>
                <Input
                  type="number"
                  step="0.01"
                  value={newMovimiento.importe}
                  onChange={(e) => setNewMovimiento({ ...newMovimiento, importe: parseFloat(e.target.value) })}
                />
              </div>
              <div className="grid gap-2">
                <Label>Categoría</Label>
                <Select
                  value={newMovimiento.categoria}
                  onValueChange={(v) => setNewMovimiento({ ...newMovimiento, categoria: v })}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Seleccionar categoría" />
                  </SelectTrigger>
                  <SelectContent>
                    {CATEGORIAS.map((cat) => (
                      <SelectItem key={cat} value={cat}>{cat}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid gap-2">
                <Label>Entidad</Label>
                <Select
                  value={newMovimiento.entidad}
                  onValueChange={(v) => setNewMovimiento({ ...newMovimiento, entidad: v })}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Seleccionar entidad" />
                  </SelectTrigger>
                  <SelectContent>
                    {ENTIDADES.map((ent) => (
                      <SelectItem key={ent} value={ent}>{ent}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <Button onClick={() => createMutation.mutate(newMovimiento)}>
                Crear
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {/* Filters */}
      <div className="grid gap-4 md:grid-cols-5 p-4 rounded-xl bg-card border border-border">
        <Select
          value={filters.entidad || 'all'}
          onValueChange={(v) => setFilters({ ...filters, entidad: v === 'all' ? undefined : v, page: 1 })}
        >
          <SelectTrigger>
            <SelectValue placeholder="Entidad" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas las entidades</SelectItem>
            {ENTIDADES.map((ent) => (
              <SelectItem key={ent} value={ent}>{ent}</SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={filters.categoria || 'all'}
          onValueChange={(v) => setFilters({ ...filters, categoria: v === 'all' ? undefined : v, page: 1 })}
        >
          <SelectTrigger>
            <SelectValue placeholder="Categoría" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas las categorías</SelectItem>
            {CATEGORIAS.map((cat) => (
              <SelectItem key={cat} value={cat}>{cat}</SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Input
          type="date"
          placeholder="Desde"
          value={filters.fecha_desde || ''}
          onChange={(e) => setFilters({ ...filters, fecha_desde: e.target.value || undefined, page: 1 })}
        />

        <Input
          type="date"
          placeholder="Hasta"
          value={filters.fecha_hasta || ''}
          onChange={(e) => setFilters({ ...filters, fecha_hasta: e.target.value || undefined, page: 1 })}
        />

        <Button 
          variant="outline" 
          onClick={() => setFilters({ page: 1, limit: 20 })}
        >
          Limpiar Filtros
        </Button>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-border overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow className="bg-muted/50">
              <TableHead>Fecha</TableHead>
              <TableHead>Descripción</TableHead>
              <TableHead>Importe</TableHead>
              <TableHead>Categoría</TableHead>
              <TableHead>Entidad</TableHead>
              <TableHead className="w-20">Acciones</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading ? (
              <TableRow>
                <TableCell colSpan={6} className="text-center py-8">
                  Cargando...
                </TableCell>
              </TableRow>
            ) : data?.items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                  No hay movimientos
                </TableCell>
              </TableRow>
            ) : (
              data?.items.map((mov) => (
                <TableRow key={mov.id} className="hover:bg-muted/30">
                  <TableCell>{mov.fecha}</TableCell>
                  <TableCell className="max-w-xs truncate">{mov.descripcion}</TableCell>
                  <TableCell className={cn(
                    "font-medium",
                    mov.importe >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {formatCurrency(mov.importe)}
                  </TableCell>
                  <TableCell>
                    {editingId === mov.id ? (
                      <div className="flex items-center gap-2">
                        <Select
                          value={editingCategoria}
                          onValueChange={setEditingCategoria}
                        >
                          <SelectTrigger className="w-32">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {CATEGORIAS.map((cat) => (
                              <SelectItem key={cat} value={cat}>{cat}</SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <Button size="icon" variant="ghost" onClick={() => handleSaveCategoria(mov.id)}>
                          <Check className="w-4 h-4 text-gain" />
                        </Button>
                        <Button size="icon" variant="ghost" onClick={() => setEditingId(null)}>
                          <X className="w-4 h-4 text-loss" />
                        </Button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-1 text-xs rounded-md bg-secondary">
                          {mov.categoria}
                        </span>
                        <Button 
                          size="icon" 
                          variant="ghost"
                          onClick={() => {
                            setEditingId(mov.id);
                            setEditingCategoria(mov.categoria);
                          }}
                        >
                          <Pencil className="w-3 h-3" />
                        </Button>
                      </div>
                    )}
                  </TableCell>
                  <TableCell>{mov.entidad}</TableCell>
                  <TableCell>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() => deleteMutation.mutate(mov.id)}
                    >
                      <Trash2 className="w-4 h-4 text-destructive" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      {/* Pagination */}
      {data && data.pages > 1 && (
        <div className="flex items-center justify-between">
          <p className="text-sm text-muted-foreground">
            Mostrando {data.items.length} de {data.total} movimientos
          </p>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="icon"
              disabled={data.page === 1}
              onClick={() => setFilters({ ...filters, page: data.page - 1 })}
            >
              <ChevronLeft className="w-4 h-4" />
            </Button>
            <span className="text-sm">
              Página {data.page} de {data.pages}
            </span>
            <Button
              variant="outline"
              size="icon"
              disabled={data.page === data.pages}
              onClick={() => setFilters({ ...filters, page: data.page + 1 })}
            >
              <ChevronRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
