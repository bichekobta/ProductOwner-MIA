export default function DashboardLoading() {
  return (
    <div className="flex flex-col h-full w-full p-4 gap-4">
      {/* Header skeleton */}
      <div className="flex items-center gap-4">
        <div className="h-8 w-8 rounded-full bg-muted animate-pulse" />
        <div className="h-6 w-32 rounded bg-muted animate-pulse" />
      </div>

      {/* Content skeleton */}
      <div className="grid auto-rows-min gap-4 md:grid-cols-3">
        <div className="aspect-video rounded-xl bg-muted animate-pulse" />
        <div className="aspect-video rounded-xl bg-muted animate-pulse" />
        <div className="aspect-video rounded-xl bg-muted animate-pulse" />
      </div>

      <div className="min-h-[400px] flex-1 rounded-xl bg-muted animate-pulse" />
    </div>
  );
}
