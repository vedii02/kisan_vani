// import React, { useState } from 'react';
// import axios from 'axios';

// const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:8002';

// function UploadPDF() {
//   const [file, setFile] = useState(null);
//   const [loading, setLoading] = useState(false);
//   const [message, setMessage] = useState('');
//   const [pdfs, setPdfs] = useState([]);

//   React.useEffect(() => {
//     fetchPDFs();
//   }, []);

//   const fetchPDFs = async () => {
//     try {
//       const res = await axios.get(`${API_BASE}/pdf/list`);
//       setPdfs(res.data.pdfs || []);
//     } catch (err) {
//       console.error('Error fetching PDFs:', err);
//     }
//   };

//   const handleDragOver = (e) => {
//     e.preventDefault();
//     e.currentTarget.classList.add('dragover');
//   };

//   const handleDragLeave = (e) => {
//     e.preventDefault();
//     e.currentTarget.classList.remove('dragover');
//   };

//   const handleDrop = (e) => {
//     e.preventDefault();
//     e.currentTarget.classList.remove('dragover');
//     const files = e.dataTransfer.files;
//     if (files.length > 0) {
//       setFile(files[0]);
//     }
//   };

//   const handleFileChange = (e) => {
//     if (e.target.files && e.target.files.length > 0) {
//       setFile(e.target.files[0]);
//     }
//   };

//   const handleUpload = async () => {
//     if (!file) {
//       setMessage('Please select a PDF file');
//       return;
//     }

//     setLoading(true);
//     setMessage('');

//     const formData = new FormData();
//     formData.append('file', file);

//     try {
//       const res = await axios.post(`${API_BASE}/pdf/upload`, formData, {
//         headers: { 'Content-Type': 'multipart/form-data' },
//       });
//       setMessage(`✓ Success: ${res.data.filename} indexed!`);
//       setFile(null);
//       fetchPDFs();
//     } catch (err) {
//       setMessage(`✗ Error: ${err.response?.data?.detail || 'Upload failed'}`);
//     } finally {
//       setLoading(false);
//     }
//   };

//   const handleDelete = async (filename) => {
//     try {
//       await axios.delete(`${API_BASE}/pdf/delete/${filename}`);
//       setMessage(`✓ Deleted: ${filename}`);
//       fetchPDFs();
//     } catch (err) {
//       setMessage(`✗ Error deleting: ${err.message}`);
//     }
//   };

//   return (
//     <div className="upload-container">
//       <h2>📄 Upload Agricultural PDFs</h2>
//       <p>Upload farmer guides, crop management PDFs for RAG knowledge base</p>

//       <div
//         className="upload-area"
//         onDragOver={handleDragOver}
//         onDragLeave={handleDragLeave}
//         onDrop={handleDrop}
//         onClick={() => document.getElementById('file-input').click()}
//       >
//         <input
//           id="file-input"
//           type="file"
//           accept=".pdf"
//           onChange={handleFileChange}
//         />
//         {file ? (
//           <>
//             <p style={{ fontSize: '16px' }}>📋 {file.name}</p>
//             <p style={{ fontSize: '12px', color: '#666' }}>Ready to upload</p>
//           </>
//         ) : (
//           <>
//             <p style={{ fontSize: '18px' }}>📤 Drag PDF here or click to select</p>
//             <p style={{ fontSize: '12px', color: '#666' }}>Only PDF files accepted</p>
//           </>
//         )}
//       </div>

//       <button onClick={handleUpload} disabled={!file || loading}>
//         {loading ? <span className="loading"></span> : '✓ Upload & Index'}
//       </button>

//       {message && (
//         <div className={`alert ${message.includes('✓') ? 'alert-success' : 'alert-error'}`}>
//           {message}
//         </div>
//       )}

//       <div className="pdf-list">
//         <h3>📚 Uploaded PDFs ({pdfs.length})</h3>
//         {pdfs.length === 0 ? (
//           <p style={{ color: '#999' }}>No PDFs uploaded yet</p>
//         ) : (
//           pdfs.map((pdf, idx) => (
//             <div key={idx} className="pdf-item">
//               <span>📄 {pdf}</span>
//               <button
//                 className="delete-btn"
//                 onClick={() => handleDelete(pdf)}
//               >
//                 Delete
//               </button>
//             </div>
//           ))
//         )}
//       </div>
//     </div>
//   );
// }

// export default UploadPDF;
