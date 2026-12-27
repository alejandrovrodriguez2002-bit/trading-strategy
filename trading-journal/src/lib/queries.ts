import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { backend } from "./backend";
import { systemTimeZone } from "./calendar";

export const useOverview = () => useQuery({ queryKey: ["overview"], queryFn: backend.overview });

export const useAbout = () => useQuery({ queryKey: ["about"], queryFn: backend.about });

export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: backend.settings });

export function useSaveSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: backend.saveSettings,
    onSuccess: (saved) => client.setQueryData(["settings"], saved),
  });
}

export const useTimeZone = () => useSettings().data?.timezone ?? systemTimeZone();
