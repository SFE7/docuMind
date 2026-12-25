package com.documind;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Service
public class DocumentService {

    private final DocumentRepository repository;
    private final ObjectMapper mapper;
    private final RestClient restClient;

    public DocumentService(
            DocumentRepository repository,
            ObjectMapper mapper,
            @Value("${ai.service.url:http://localhost:8000}") String aiServiceUrl
    ) {
        this.repository = repository;
        this.mapper = mapper;
        this.restClient = RestClient.builder().baseUrl(aiServiceUrl).build();
    }

    @Async
    public void processAsync(UUID id, byte[] bytes, String filename, String contentType, String method) {
        DocumentEntity entity = repository.findById(id).orElse(null);
        if (entity == null) {
            return;
        }
        entity.setStatus("PROCESSING");
        repository.save(entity);

        try {
            ByteArrayResource resource = new ByteArrayResource(bytes) {
                @Override
                public String getFilename() {
                    return filename;
                }
            };

            MultiValueMap<String, Object> extractBody = new LinkedMultiValueMap<>();
            extractBody.add("file", resource);
            extractBody.add("method", method);

            String extractJson = restClient.post()
                    .uri("/extract")
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .body(extractBody)
                    .retrieve()
                    .body(String.class);

            JsonNode root = mapper.readTree(extractJson);
            JsonNode issuesNode = root.get("issues");

            Map<String, Object> fields = new LinkedHashMap<>();
            root.fields().forEachRemaining(e -> {
                if (!"issues".equals(e.getKey())) {
                    fields.put(e.getKey(), e.getValue());
                }
            });

            entity.setFieldsJson(mapper.writeValueAsString(fields));
            entity.setIssuesJson(issuesNode != null ? mapper.writeValueAsString(issuesNode) : "[]");
            entity.setStatus("READY");
            entity.setErrorMessage(null);
            repository.save(entity);

            MultiValueMap<String, Object> ingestBody = new LinkedMultiValueMap<>();
            ingestBody.add("file", resource);
            ingestBody.add("document_id", id.toString());

            restClient.post()
                    .uri("/ingest")
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .body(ingestBody)
                    .retrieve()
                    .toBodilessEntity();
        } catch (Exception ex) {
            entity.setStatus("FAILED");
            entity.setErrorMessage(ex.getMessage());
            repository.save(entity);
        }
    }

    public Map<String, Object> forwardChat(UUID id, String question) {
        Map<String, String> payload = Map.of(
                "document_id", id.toString(),
                "question", question
        );
        String response = restClient.post()
                .uri("/chat")
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(String.class);
        try {
            return mapper.readValue(response, new TypeReference<>() {});
        } catch (Exception ex) {
            throw new RuntimeException("Failed to parse chat response", ex);
        }
    }
}
