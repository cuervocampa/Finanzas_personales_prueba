import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { importMovimientos, confirmImport } from '@/services/api';
import type { Movimiento, Entidad } from '@/types/finance';
import { Button } from '@/components/ui/button';
import { 
  Select, 
  SelectContent, 
  SelectItem, 
  SelectTrigger, 
  SelectValue 
} from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Upload, FileSpreadsheet, CheckCircle2, AlertCircle } from 'lucide-react';
import { toast } from 'sonner';
import { cn } from '@/lib/utils';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';

const ENTIDADES: Entidad[] = ['ING', 'Revolut', 'Bankinter', 'BBVA', 'Santander', 'CaixaBank', 'Otro'];

export default function ImportarExtractos() {
  const [entidad, setEntidad] = useState<string>('');
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<{
    nuevos: Movimiento[];
    duplicados: Movimiento[];
  } | null>(null);

  const importMutation = useMutation({
    mutationFn: () => importMovimientos(file!, entidad),
    onSuccess: (data) => {
      setPreview({ nuevos: data.nuevos, duplicados: data.duplicados });
      toast.success(`${data.total_nuevos} nuevos, ${data.total_duplicados} duplicados`);
    },
    onError: () => toast.error('Error al procesar archivo'),
  });

  const confirmMutation = useMutation({
    mutationFn: () => confirmImport(preview!.nuevos),
    onSuccess: (data) => {
      toast.success(`${data.imported} movimientos importados`);
      setFile(null);
      setPreview(null);
      setEntidad('');
    },
    onError: () => toast.error('Error al importar'),
  });

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('es-ES', {
      style: 'currency',
      currency: 'EUR',
    }).format(value);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
      setPreview(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Importar Extractos</h1>
        <p className="text-muted-foreground">Sube extractos bancarios en Excel o CSV</p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Upload Form */}
        <div className="rounded-xl bg-card border border-border p-6 space-y-4">
          <div className="grid gap-2">
            <Label>Entidad Bancaria</Label>
            <Select value={entidad} onValueChange={setEntidad}>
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

          <div className="grid gap-2">
            <Label>Archivo</Label>
            <div className="relative">
              <input
                type="file"
                accept=".xlsx,.xls,.csv"
                onChange={handleFileChange}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              />
              <div className={cn(
                "flex items-center justify-center gap-3 p-8 border-2 border-dashed rounded-lg transition-colors",
                file ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"
              )}>
                {file ? (
                  <>
                    <FileSpreadsheet className="w-8 h-8 text-primary" />
                    <div>
                      <p className="font-medium">{file.name}</p>
                      <p className="text-sm text-muted-foreground">
                        {(file.size / 1024).toFixed(1)} KB
                      </p>
                    </div>
                  </>
                ) : (
                  <>
                    <Upload className="w-8 h-8 text-muted-foreground" />
                    <div className="text-center">
                      <p className="font-medium">Arrastra o haz click</p>
                      <p className="text-sm text-muted-foreground">Excel o CSV</p>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          <Button 
            className="w-full" 
            disabled={!entidad || !file || importMutation.isPending}
            onClick={() => importMutation.mutate()}
          >
            {importMutation.isPending ? 'Procesando...' : 'Vista Previa'}
          </Button>
        </div>

        {/* Stats */}
        {preview && (
          <div className="rounded-xl bg-card border border-border p-6 space-y-4">
            <h3 className="font-semibold text-lg">Resumen</h3>
            <div className="grid grid-cols-2 gap-4">
              <div className="p-4 rounded-lg bg-gain-soft">
                <div className="flex items-center gap-2 text-gain">
                  <CheckCircle2 className="w-5 h-5" />
                  <span className="font-medium">Nuevos</span>
                </div>
                <p className="text-2xl font-bold mt-2">{preview.nuevos.length}</p>
              </div>
              <div className="p-4 rounded-lg bg-loss-soft">
                <div className="flex items-center gap-2 text-loss">
                  <AlertCircle className="w-5 h-5" />
                  <span className="font-medium">Duplicados</span>
                </div>
                <p className="text-2xl font-bold mt-2">{preview.duplicados.length}</p>
              </div>
            </div>
            <Button 
              className="w-full" 
              disabled={preview.nuevos.length === 0 || confirmMutation.isPending}
              onClick={() => confirmMutation.mutate()}
            >
              {confirmMutation.isPending ? 'Importando...' : `Importar ${preview.nuevos.length} Movimientos`}
            </Button>
          </div>
        )}
      </div>

      {/* Preview Table */}
      {preview && preview.nuevos.length > 0 && (
        <div className="rounded-xl border border-border overflow-hidden">
          <div className="p-4 bg-muted/50 border-b border-border">
            <h3 className="font-semibold">Vista Previa - Nuevos Movimientos</h3>
          </div>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Fecha</TableHead>
                <TableHead>Descripción</TableHead>
                <TableHead>Importe</TableHead>
                <TableHead>Categoría</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {preview.nuevos.slice(0, 10).map((mov, idx) => (
                <TableRow key={idx}>
                  <TableCell>{mov.fecha}</TableCell>
                  <TableCell className="max-w-xs truncate">{mov.descripcion}</TableCell>
                  <TableCell className={cn(
                    "font-medium",
                    mov.importe >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {formatCurrency(mov.importe)}
                  </TableCell>
                  <TableCell>{mov.categoria}</TableCell>
                </TableRow>
              ))}
              {preview.nuevos.length > 10 && (
                <TableRow>
                  <TableCell colSpan={4} className="text-center text-muted-foreground">
                    ... y {preview.nuevos.length - 10} más
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
