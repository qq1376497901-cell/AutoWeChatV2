# AutoWeChat Java Service

This directory is the new Java backend (`Spring Boot + Spring AI`).

## Run

Requirements:

- JDK 21+
- Maven 3.9+

```bash
cd service
java -version
mvn clean spring-boot:run
```

## API

- Base URL: `http://localhost:8080`
- Swagger: `http://localhost:8080/swagger-ui/index.html`
- OpenAPI: `http://localhost:8080/v3/api-docs`

## Notes

- Legacy Python backend is preserved in `service-python`.
- Spring AI is disabled by default to allow startup without OpenAI key. To enable OpenAI chat, set `SPRING_AI_MODEL_CHAT=openai` and `SPRING_AI_OPENAI_API_KEY=...`.
- Current Java migration includes:
  - AI config/persona/recommendation core APIs
  - Persona train/profile/corrections
  - Basic contacts/messages/sessions compatibility endpoints
  - Flyway core table migration (`V1__init_core_tables.sql`)
