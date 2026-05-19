export function KanbanSkeleton() {
  return (
    <div className="h-full overflow-x-auto">
      <div className="flex gap-4 min-w-max p-6">
        {[...Array(3)].map((_, i) => (
          <div
            key={i}
            className="flex-shrink-0 w-80 bg-gray-800 rounded-lg p-4"
          >
            {/* Column Header */}
            <div className="flex items-center justify-between mb-4">
              <div className="h-6 w-24 bg-gray-700 rounded animate-pulse" />
              <div className="h-6 w-6 bg-gray-700 rounded animate-pulse" />
            </div>

            {/* Tasks */}
            <div className="space-y-3">
              {[...Array(3)].map((_, j) => (
                <div
                  key={j}
                  className="bg-gray-900 rounded-lg p-3"
                >
                  <div className="h-4 w-3/4 bg-gray-700 rounded animate-pulse mb-2" />
                  <div className="h-3 w-1/2 bg-gray-700 rounded animate-pulse" />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
