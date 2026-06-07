import { useState, useCallback } from 'react';
import { Upload, FileSpreadsheet, AlertCircle } from 'lucide-react';
import { uploadFile } from '../api';
import { UploadResponse } from '../types';

interface Props {
  onSuccess: (data: UploadResponse) => void;
}

export default function FileUpload({ onSuccess }: Props) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFile = useCallback(async (file: File) => {
    if (!file.name.endsWith('.xlsx') && !file.name.endsWith('.xls')) {
      setError('Solo se aceptan archivos Excel (.xlsx o .xls)');
      return;
    }

    setError(null);
    setIsUploading(true);

    try {
      const data = await uploadFile(file);
      onSuccess(data);
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : 'Error al subir el archivo';
      setError(errorMsg);
    } finally {
      setIsUploading(false);
    }
  }, [onSuccess]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }, [handleFile]);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback(() => {
    setIsDragging(false);
  }, []);

  const handleInputChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  }, [handleFile]);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">
          Sube tu archivo de keywords
        </h2>
        <p className="text-gray-600">
          Sube un archivo Excel con una columna de keywords para analizar la intención de búsqueda
          y agruparlas en clústeres semánticos basándose en los SERPs reales.
        </p>
      </div>

      <div
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        className={`relative border-2 border-dashed rounded-2xl p-12 text-center transition-all cursor-pointer
          ${isDragging
            ? 'border-brand-500 bg-brand-50 scale-[1.02]'
            : 'border-gray-300 hover:border-brand-400 hover:bg-gray-50'
          }
          ${isUploading ? 'opacity-60 pointer-events-none' : ''}
        `}
      >
        <input
          type="file"
          accept=".xlsx,.xls"
          onChange={handleInputChange}
          className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          disabled={isUploading}
        />

        <div className="flex flex-col items-center gap-4">
          {isUploading ? (
            <div className="w-16 h-16 rounded-full bg-brand-100 flex items-center justify-center animate-pulse">
              <FileSpreadsheet className="w-8 h-8 text-brand-600" />
            </div>
          ) : (
            <div className="w-16 h-16 rounded-full bg-brand-100 flex items-center justify-center">
              <Upload className="w-8 h-8 text-brand-600" />
            </div>
          )}

          <div>
            <p className="text-lg font-medium text-gray-900">
              {isUploading ? 'Procesando archivo...' : 'Arrastra tu Excel aquí'}
            </p>
            <p className="text-sm text-gray-500 mt-1">
              o haz clic para seleccionar un archivo .xlsx
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0" />
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      <div className="mt-8 bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="font-semibold text-gray-900 mb-3">Formato esperado del Excel:</h3>
        <ul className="space-y-2 text-sm text-gray-600">
          <li className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 bg-brand-500 rounded-full" />
            Una columna con las keywords (nombrada "Keyword", "Keywords", "Query" o la primera columna)
          </li>
          <li className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 bg-brand-500 rounded-full" />
            Columnas adicionales opcionales (volumen, dificultad, etc.) se preservarán
          </li>
          <li className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 bg-brand-500 rounded-full" />
            Sin límite de keywords, pero el tiempo de análisis aumenta (~15s por keyword)
          </li>
        </ul>
      </div>
    </div>
  );
}
