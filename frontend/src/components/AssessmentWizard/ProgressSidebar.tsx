import React from 'react';
import { Check } from 'lucide-react';

interface ProgressItem {
  id: string;
  label: string;
  icon: string;
  status: 'completed' | 'current' | 'upcoming';
}

interface ProgressSidebarProps {
  items: ProgressItem[];
  currentStep: number;
  totalSteps: number;
}

const ProgressSidebar: React.FC<ProgressSidebarProps> = ({
  items,
  currentStep,
  totalSteps
}) => {
  const progressPercentage = Math.round((currentStep / totalSteps) * 100);

  return (
    <div className="bg-white rounded-xl shadow-lg p-6 border border-gray-200 h-full">
      {/* Progress Header */}
      <div className="mb-6">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-gray-600">
            Step {currentStep + 1} of {totalSteps}
          </span>
          <span className="text-sm font-bold text-blue-600">
            {progressPercentage}%
          </span>
        </div>

        {/* Progress Bar */}
        <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-blue-500 to-blue-600 rounded-full transition-all duration-500"
            style={{ width: `${progressPercentage}%` }}
          />
        </div>
      </div>

      {/* Step List */}
      <div className="space-y-1">
        {items.map((item, index) => (
          <div
            key={item.id}
            className={`flex items-center gap-3 p-3 rounded-lg transition-all ${
              item.status === 'current'
                ? 'bg-blue-50 border border-blue-200'
                : item.status === 'completed'
                ? 'bg-green-50'
                : 'hover:bg-gray-50'
            }`}
          >
            {/* Status Icon */}
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium flex-shrink-0 ${
                item.status === 'completed'
                  ? 'bg-green-500 text-white'
                  : item.status === 'current'
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-200 text-gray-500'
              }`}
            >
              {item.status === 'completed' ? (
                <Check className="w-4 h-4" />
              ) : (
                <span>{item.icon}</span>
              )}
            </div>

            {/* Label */}
            <span
              className={`text-sm font-medium ${
                item.status === 'current'
                  ? 'text-blue-800'
                  : item.status === 'completed'
                  ? 'text-green-700'
                  : 'text-gray-500'
              }`}
            >
              {item.label}
            </span>

            {/* Arrow indicator for current */}
            {item.status === 'current' && (
              <span className="ml-auto text-blue-600">➜</span>
            )}
          </div>
        ))}
      </div>

      {/* Help Text */}
      <div className="mt-6 pt-4 border-t border-gray-200">
        <p className="text-xs text-gray-500 text-center">
          Your progress is saved automatically
        </p>
      </div>
    </div>
  );
};

export default ProgressSidebar;
