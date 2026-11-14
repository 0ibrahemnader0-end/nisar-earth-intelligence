import React from 'react';
import { useTranslation } from 'react-i18next';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import { TimeSeriesPoint } from '../../api/types';

export interface TimeSeriesChartProps {
  data?: TimeSeriesPoint[];
  unit?: string;
  serviceId?: string;
}

export const TimeSeriesChart: React.FC<TimeSeriesChartProps> = ({
  data = [],
  unit,
  serviceId,
}) => {
  const { t } = useTranslation();

  // Pick stroke color based on service
  const getLineColor = () => {
    switch (serviceId) {
      case 'flood':
        return '#0284c7'; // ocean blue
      case 'urban':
        return '#f59e0b'; // amber
      case 'subsidence':
        return '#0d9488'; // teal
      case 'earthquake':
        return '#e11d48'; // red
      default:
        return '#0d9488';
    }
  };

  if (!data || data.length <= 1) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-8 shadow-sm flex flex-col items-center justify-center text-center my-4">
        <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center text-xl mb-3">
          📈
        </div>
        <p className="text-sm text-slate-500 font-medium max-w-md">
          {t('results.noChartData')}
        </p>
      </div>
    );
  }

  const chartUnit = unit || data[0]?.unit || '';
  const strokeColor = getLineColor();

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 shadow-sm my-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-base font-bold text-slate-800 flex items-center gap-2">
          <span>📈</span>
          <span>{t('results.timeSeries')}</span>
        </h3>
        {chartUnit && (
          <span className="text-xs font-semibold text-slate-500 bg-slate-100 px-2.5 py-1 rounded-md">
            {chartUnit}
          </span>
        )}
      </div>

      <div className="w-full h-72 sm:h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart
            data={data}
            margin={{ top: 10, right: 20, left: 10, bottom: 20 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
            <XAxis
              dataKey="date"
              stroke="#94a3b8"
              fontSize={11}
              tickLine={false}
              dy={10}
            />
            <YAxis
              stroke="#94a3b8"
              fontSize={11}
              tickLine={false}
              dx={-5}
              unit={chartUnit ? ` ${chartUnit}` : ''}
            />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  return (
                    <div className="bg-slate-900 text-white text-xs px-3 py-2 rounded-lg shadow-xl border border-slate-700">
                      <div className="text-slate-400 mb-1">{label}</div>
                      <div className="font-bold text-teal-400 flex items-center gap-1">
                        <span>{payload[0].value}</span>
                        <span>{chartUnit}</span>
                      </div>
                    </div>
                  );
                }
                return null;
              }}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke={strokeColor}
              strokeWidth={2.5}
              dot={{ r: 4, fill: strokeColor, strokeWidth: 2, stroke: '#ffffff' }}
              activeDot={{ r: 6, fill: strokeColor, stroke: '#ffffff', strokeWidth: 2 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default TimeSeriesChart;
