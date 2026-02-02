import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { importPosiciones } from '@/services/api';
import { Button } from '@/components/ui/button';
import { Upload, FileSpreadsheet, CheckCircle2 } from 'lucide-react';
import { toast } from 'sonner';
import { cn } from '@/lib/utils';

export default function ImportarInversiones() {
  const [file, setFile] = useState<File | null>(null);

  const importMutation = useMutation({
    mutationFn: () => importPosiciones(file!),
    onSuccess: (data) => {
      toast.success(`${data.imported} posiciones importadas`);
      setFile(null);
    },
    onError: () => toast.error('Error al importar'),
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFile = e.target.files?.[0];
    if (selectedFile) {
      setFile(selectedFile);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Importar Inversiones</h1>
        <p className="text-muted-foreground">Sube un Excel con tus posiciones (pestañas: Valores, Criptos)</p>
      </div>

      <div className="max-w-xl">
        <div className="rounded-xl bg-card border border-border p-6 space-y-6">
          <div className="grid gap-2">
            <div className="relative">
              <input
                type="file"
                accept=".xlsx,.xls"
                onChange={handleFileChange}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              />
              <div className={cn(
                "flex items-center justify-center gap-3 p-12 border-2 border-dashed rounded-lg transition-colors",
                file ? "border-primary bg-primary/5" : "border-border hover:border-primary/50"
              )}>
                {file ? (
                  <>
                    <FileSpreadsheet className="w-10 h-10 text-primary" />
                    <div>
                      <p className="font-medium text-lg">{file.name}</p>
                      <p className="text-sm text-muted-foreground">
                        {(file.size / 1024).toFixed(1)} KB
                      </p>
                    </div>
                  </>
                ) : (
                  <>
                    <Upload className="w-10 h-10 text-muted-foreground" />
                    <div className="text-center">
                      <p className="font-medium text-lg">Arrastra o haz click</p>
                      <p className="text-sm text-muted-foreground">
                        Archivo Excel con pestañas "Valores" y "Criptos"
                      </p>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          <Button 
            className="w-full" 
            size="lg"
            disabled={!file || importMutation.isPending}
            onClick={() => importMutation.mutate()}
          >
            {importMutation.isPending ? 'Importando...' : 'Importar Posiciones'}
          </Button>

          {importMutation.isSuccess && (
            <div className="flex items-center gap-2 p-4 rounded-lg bg-gain-soft text-gain">
              <CheckCircle2 className="w-5 h-5" />
              <span>Importación completada correctamente</span>
            </div>
          )}
        </div>

        {/* Instructions */}
        <div className="mt-6 p-4 rounded-xl bg-muted/50">
          <h4 className="font-medium mb-2">Formato esperado:</h4>
          <ul className="text-sm text-muted-foreground space-y-1">
            <li>• Pestaña <strong>"Valores"</strong>: ticker, nombre, tipo, broker, cantidad, precio_compra</li>
            <li>• Pestaña <strong>"Criptos"</strong>: ticker, nombre, exchange, cantidad, precio_compra</li>
            <li>• Los precios deben estar en EUR</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
