import { Skeleton } from "@/components/ui/primitives";

export default function AppLoading() {
  return (
    <div
      className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8"
      aria-label="Loading GramBiz AI"
    >
      <Skeleton className="h-36 w-full rounded-2xl" />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Skeleton className="h-96 w-full rounded-2xl lg:col-span-5" />
        <Skeleton className="h-96 w-full rounded-2xl lg:col-span-7" />
      </div>
    </div>
  );
}
