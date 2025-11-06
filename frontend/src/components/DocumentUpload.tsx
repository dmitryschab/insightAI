import React, { useState, useRef } from 'react';
import './DocumentUpload.css';

interface DocumentUploadProps {
  onUpload: (file: File) => Promise<void>;
}

const DocumentUpload: React.FC<DocumentUploadProps> = ({ onUpload }) => {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadQueue, setUploadQueue] = useState<string[]>([]);
  const [currentFile, setCurrentFile] = useState<string>('');
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      await handleFiles(Array.from(e.dataTransfer.files));
    }
  };

  const handleChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    e.preventDefault();
    if (e.target.files && e.target.files.length > 0) {
      await handleFiles(Array.from(e.target.files));
    }
  };

  const handleFiles = async (files: File[]) => {
    const validFiles: File[] = [];
    const invalidFiles: string[] = [];

    const allowedTypes = ['text/plain', 'text/markdown', 'application/pdf'];
    const allowedExtensions = ['.txt', '.md', '.pdf'];

    files.forEach((file) => {
      const extension = '.' + file.name.split('.').pop()?.toLowerCase();
      if (allowedTypes.includes(file.type) || allowedExtensions.includes(extension)) {
        validFiles.push(file);
      } else {
        invalidFiles.push(file.name);
      }
    });

    if (invalidFiles.length > 0) {
      alert(`Invalid file types: ${invalidFiles.join(', ')}\nOnly TXT, MD, and PDF files are supported.`);
    }

    if (validFiles.length > 0) {
      await uploadFiles(validFiles);
    }
  };

  const uploadFiles = async (files: File[]) => {
    setUploading(true);
    setUploadQueue(files.map(f => f.name));
    setCurrentFile(`Uploading ${files.length} files...`);

    // Upload files in parallel (up to 3 at a time)
    const maxConcurrent = 3;
    const results: Array<{ file: string; success: boolean }> = [];

    for (let i = 0; i < files.length; i += maxConcurrent) {
      const batch = files.slice(i, i + maxConcurrent);
      const batchPromises = batch.map(async (file) => {
        try {
          await onUpload(file);
          setUploadQueue((prev) => prev.filter(name => name !== file.name));
          return { file: file.name, success: true };
        } catch (error) {
          console.error(`Error uploading ${file.name}:`, error);
          setUploadQueue((prev) => prev.filter(name => name !== file.name));
          return { file: file.name, success: false };
        }
      });

      const batchResults = await Promise.all(batchPromises);
      results.push(...batchResults);
    }

    const failed = results.filter(r => !r.success);
    if (failed.length > 0) {
      alert(`Failed to upload ${failed.length} file(s): ${failed.map(f => f.file).join(', ')}`);
    }

    setUploading(false);
    setCurrentFile('');
    if (inputRef.current) {
      inputRef.current.value = '';
    }
  };

  const onButtonClick = () => {
    inputRef.current?.click();
  };

  return (
    <div className="upload-container">
      <form
        className={`upload-form ${dragActive ? 'drag-active' : ''}`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onSubmit={(e) => e.preventDefault()}
      >
        <input
          ref={inputRef}
          type="file"
          className="upload-input"
          accept=".txt,.md,.pdf"
          multiple
          onChange={handleChange}
        />

        <div className="upload-label">
          {uploading ? (
            <div className="uploading">
              <div className="spinner"></div>
              <p>Uploading: {currentFile}</p>
              {uploadQueue.length > 0 && (
                <p className="upload-queue">
                  {uploadQueue.length} file{uploadQueue.length > 1 ? 's' : ''} remaining
                </p>
              )}
            </div>
          ) : (
            <>
              <p className="upload-icon">📄</p>
              <p>Drag and drop your files here or</p>
              <button
                type="button"
                className="upload-button"
                onClick={onButtonClick}
              >
                Browse Files
              </button>
              <p className="upload-hint">Supported formats: TXT, MD, PDF (Multiple files allowed)</p>
            </>
          )}
        </div>
      </form>
    </div>
  );
};

export default DocumentUpload;
