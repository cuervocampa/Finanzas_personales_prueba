import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import Dashboard from "./pages/Dashboard";
import Movimientos from "./pages/Movimientos";
import ImportarExtractos from "./pages/ImportarExtractos";
import Cartera from "./pages/Cartera";
import ImportarInversiones from "./pages/ImportarInversiones";
import Radar from "./pages/Radar";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <Sonner />
      <BrowserRouter>
        <AppLayout>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/movimientos" element={<Movimientos />} />
            <Route path="/importar" element={<ImportarExtractos />} />
            <Route path="/cartera" element={<Cartera />} />
            <Route path="/importar-inversiones" element={<ImportarInversiones />} />
            <Route path="/radar" element={<Radar />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </AppLayout>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
