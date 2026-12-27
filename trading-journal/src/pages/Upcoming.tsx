import { BookOpen, FileText, Images, type LucideIcon, Mic, TriangleAlert } from "lucide-react";
import { EmptyState, Page } from "../components/ui";

interface Section {
  path: string;
  title: string;
  icon: LucideIcon;
  empty: string;
  description: string;
}

export const UPCOMING: Section[] = [
  {
    path: "trades",
    title: "Trades",
    icon: BookOpen,
    empty: "Aún no hay operaciones",
    description:
      "Cada trade tendrá su expediente con datos del broker, capturas, voz, notas y etiquetas. Llega en la fase 2.",
  },
  {
    path: "errores",
    title: "Análisis de errores",
    icon: TriangleAlert,
    empty: "Sin errores etiquetados",
    description: "Agrupará los errores que tú declares y su efecto en el resultado. Llega en la fase 6.",
  },
  {
    path: "capturas",
    title: "Capturas",
    icon: Images,
    empty: "Sin capturas",
    description: "Reunirá tus capturas en orden cronológico para compararlas. Los atajos globales llegan en la fase 4.",
  },
  {
    path: "notas-de-voz",
    title: "Notas de voz",
    icon: Mic,
    empty: "Sin notas de voz",
    description: "Guardará el audio original junto a su transcripción. La grabación llega en la fase 5.",
  },
  {
    path: "reportes",
    title: "Reportes",
    icon: FileText,
    empty: "Sin reportes",
    description: "Resumirá tu actividad por día, semana y mes. Llega en la fase 7.",
  },
];

export function Upcoming({ title, icon, empty, description }: Section) {
  return (
    <Page title={title}>
      <div className="flex min-h-96 rounded-xl border border-line bg-surface">
        <EmptyState icon={icon} title={empty}>
          {description}
        </EmptyState>
      </div>
    </Page>
  );
}
