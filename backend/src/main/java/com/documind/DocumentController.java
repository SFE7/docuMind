package com.documind;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    private static final Path STORAGE_DIR = Path.of("uploads");

    private final DocumentRepository repository;
    private final DocumentService service;
    private final ObjectMapper mapper;

    public DocumentController(DocumentRepository repository, DocumentService service, ObjectMapper mapper) {
        this.repository = repository;
        this.service = service;
        this.mapper = mapper;
    }

    @GetMapping
    public List<DocumentEntity> list() {
        return repository.findAllByOrderByCreatedAtDesc();
    }

    @GetMapping("/{id}")
    public DocumentEntity get(@PathVariable UUID id) {
        return findOrThrow(id);
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public DocumentEntity upload(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "method", defaultValue = "ocr") String method
    ) throws IOException {
        if (file.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Uploaded file is empty");
        }
        String filename = file.getOriginalFilename() != null ? file.getOriginalFilename() : "document.pdf";
        String contentType = file.getContentType() != null ? file.getContentType() : "application/octet-stream";
        byte[] bytes = file.getBytes();

        DocumentEntity entity = new DocumentEntity();
        entity.setFilename(filename);
        entity.setContentType(contentType);
        entity.setMethod("vision".equalsIgnoreCase(method) ? "vision" : "ocr");
        entity.setStatus("PENDING");
        entity = repository.save(entity);

        Files.createDirectories(STORAGE_DIR);
        Files.write(STORAGE_DIR.resolve(entity.getId().toString()), bytes);

        service.processAsync(entity.getId(), bytes, filename, contentType, entity.getMethod());
        return entity;
    }

    @GetMapping("/{id}/file")
    public ResponseEntity<Resource> getFile(@PathVariable UUID id) {
        DocumentEntity entity = findOrThrow(id);
        Path path = STORAGE_DIR.resolve(id.toString());
        if (!Files.exists(path)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Stored file not found");
        }
        MediaType mediaType = MediaType.APPLICATION_OCTET_STREAM;
        if (entity.getContentType() != null && !entity.getContentType().isBlank()) {
            mediaType = MediaType.parseMediaType(entity.getContentType());
        }
        Resource resource = new FileSystemResource(path);
        return ResponseEntity.ok()
                .contentType(mediaType)
                .header(HttpHeaders.ACCEPT_RANGES, "bytes")
                .header(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"" + entity.getFilename() + "\"")
                .body(resource);
    }

    @PutMapping("/{id}/fields")
    public DocumentEntity updateFields(@PathVariable UUID id, @RequestBody Map<String, Object> fields) throws IOException {
        DocumentEntity entity = findOrThrow(id);
        entity.setFieldsJson(mapper.writeValueAsString(fields));
        return repository.save(entity);
    }

    @PostMapping("/{id}/approve")
    public DocumentEntity approve(@PathVariable UUID id) {
        DocumentEntity entity = findOrThrow(id);
        entity.setStatus("APPROVED");
        return repository.save(entity);
    }

    @PostMapping("/{id}/reject")
    public DocumentEntity reject(@PathVariable UUID id) {
        DocumentEntity entity = findOrThrow(id);
        entity.setStatus("REJECTED");
        return repository.save(entity);
    }

    @PostMapping("/{id}/chat")
    public Map<String, Object> chat(@PathVariable UUID id, @RequestBody Map<String, String> body) {
        findOrThrow(id);
        String question = body.getOrDefault("question", "").trim();
        if (question.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Question is required");
        }
        return service.forwardChat(id, question);
    }

    private DocumentEntity findOrThrow(UUID id) {
        return repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Document not found"));
    }
}
